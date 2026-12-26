"""Dip Radar backend (Tier 1). Standard library only.
Run: python scan.py   ->  writes docs/latest.json
All scoring formulas are documented in the functions below."""
import csv, io, json, math, os, statistics, sys, time
import urllib.error, urllib.parse, urllib.request
import engine, ledger
from datetime import datetime, timezone

UA = {"User-Agent": "Mozilla/5.0 (DipRadar personal research tool)"}
HERE = os.path.dirname(os.path.abspath(__file__))
ERRORS = []


# ---------------------------------------------------------------- fetching
def http(url, tries=3, timeout=15):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))  # back off (rate limits)


def fetch_yahoo(sym):
    """Daily closes, 10 years. Dates use the exchange's local calendar day."""
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           + urllib.parse.quote(sym) + "?range=10y&interval=1d")
    r = json.loads(http(url))["chart"]["result"][0]
    off = r["meta"].get("gmtoffset", 0)
    q = r["indicators"]["quote"][0]
    n = len(r["timestamp"])
    col = lambda k: q.get(k) or [None] * n
    dates, closes, vols, opens, highs, lows = [], [], [], [], [], []
    for t, c, v, o_, h_, l_ in zip(r["timestamp"], q["close"], col("volume"), col("open"), col("high"), col("low")):
        if c is None:
            continue
        dates.append(datetime.fromtimestamp(t + off, timezone.utc).strftime("%Y-%m-%d"))
        closes.append(float(c))
        vols.append(v or 0)
        opens.append(float(o_) if o_ is not None else float(c))
        highs.append(max(float(h_), float(c)) if h_ is not None else float(c))
        lows.append(min(float(l_), float(c)) if l_ is not None else float(c))
    return {"dates": dates, "closes": closes, "opens": opens, "highs": highs, "lows": lows, "vols": vols,
            "currency": r["meta"].get("currency", ""), "live": r["meta"].get("regularMarketPrice")}


STOOQ = {"fails": 0}


def fetch_stooq_last(code):
    """Second source for US stocks/indices: last daily close (date, close).
    Stooq now needs a free API key (secret STOOQ_API_KEY). Without one this returns None immediately: the probe showed
    keyless requests hang for ~50 s each, which would stall the scan. After 3 failures it stops for the rest of the run."""
    key = os.environ.get("STOOQ_API_KEY")
    if not key or STOOQ["fails"] >= 3:
        return None
    try:
        txt = http("https://stooq.com/q/d/l/?s=%s&i=d&apikey=%s" % (urllib.parse.quote(code), key), tries=1, timeout=10)
    except Exception:
        STOOQ["fails"] += 1
        raise
    if not txt.lstrip().lower().startswith("date,"):
        STOOQ["fails"] += 1
        raise ValueError("Stooq returned no CSV (quota reached or bad key)")
    rows = list(csv.DictReader(io.StringIO(txt)))
    rows = [r for r in rows if r.get("Close") not in (None, "", "null")]
    if not rows:
        return None
    return rows[-1]["Date"], float(rows[-1]["Close"])


def fetch_binance(pair, years=10):
    """Crypto daily candles from Binance's public market-data host (works from GitHub; api.binance.com does not).
    Prices are USDT pairs and are labelled USDT, never as USD. Volume is base-asset volume."""
    base = "https://data-api.binance.vision/api/v3/klines?symbol=%s&interval=1d&limit=1000" % pair
    rows, end = [], None
    for _ in range(years * 365 // 1000 + 2):
        chunk = json.loads(http(base + ("&endTime=%d" % end if end else ""), tries=2, timeout=15))
        if not chunk:
            break
        rows = chunk + rows
        if len(chunk) < 1000:
            break
        end = chunk[0][0] - 1
    if len(rows) < 60:
        raise ValueError("only %d daily candles" % len(rows))
    f = lambda i: [float(r[i]) for r in rows]
    closes = f(4)
    return {"dates": [datetime.fromtimestamp(r[0] / 1000, timezone.utc).strftime("%Y-%m-%d") for r in rows],
            "closes": closes, "opens": f(1), "highs": f(2), "lows": f(3), "vols": f(5), "currency": "USDT", "live": closes[-1]}


def fetch_history(a):
    """Provider dispatch: Binance for crypto (Yahoo fallback if the asset has one), Yahoo for everything else."""
    if a.get("provider") == "binance":
        try:
            h = fetch_binance(a["pair"])
            h["source"] = "Binance (%s)" % a["pair"]
            return h
        except Exception as e:
            if a.get("yahoo"):
                h = fetch_yahoo(a["yahoo"])
                h["source"] = "Yahoo Finance (Binance failed: %s)" % str(e)[:50]
                return h
            raise
    h = fetch_yahoo(a["symbol"])
    h["source"] = "Yahoo Finance"
    return h


def fetch_all(cfg):
    """Downloads every asset with a small worker pool, a time budget and one retry pass. Core assets come first in config.json,
    so if the budget runs out the small caps are dropped, not the indices. Failures are listed, never hidden."""
    from concurrent.futures import ThreadPoolExecutor
    sc = cfg.get("scan", {})
    workers, budget, pause = sc.get("fetch_workers", 3), sc.get("fetch_budget_seconds", 1500), sc.get("fetch_pause_seconds", 0.3)
    start = time.time()
    hist, failed = {}, []

    def work(a):
        if time.time() - start > budget:
            return a, None, "skipped: time budget reached"
        try:
            return a, fetch_history(a), None
        except Exception as e:
            return a, None, str(e)[:100]
        finally:
            time.sleep(pause)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for a, h, err in ex.map(work, cfg["assets"]):
            if h:
                hist[a["symbol"]] = h
            else:
                failed.append((a, err))
    if failed and time.time() - start < budget:
        time.sleep(10)      # let any rate limit cool down, then retry each failure once
        still = []
        for a, err in failed:
            if err.startswith("skipped"):
                still.append((a, err))
                continue
            try:
                hist[a["symbol"]] = fetch_history(a)
            except Exception as e:
                still.append((a, str(e)[:100]))
            time.sleep(0.5)
        failed = still
    for a, err in failed:
        ERRORS.append("%s: %s" % (a["symbol"], err))
    return hist


def fetch_coingecko(ids):
    url = ("https://api.coingecko.com/api/v3/simple/price?vs_currencies=usd&ids="
           + ",".join(ids))
    return json.loads(http(url))


def parse_amfi(text, isins):
    """AMFI file: code;isin;isin2;name;plan;option;NAV;date  (last two fields = NAV, date)."""
    out = {}
    for line in text.split("\n"):
        f = line.strip().split(";")
        if len(f) < 6:
            continue
        for isin in isins:
            if isin in (f[1], f[2]):
                try:
                    nav = float(f[-2])
                except ValueError:
                    continue
                if nav > 0:
                    out[isin] = {"nav": nav, "date": f[-1]}
    return out


def amfi_date(s):
    return datetime.strptime(s, "%d-%b-%Y").strftime("%Y-%m-%d")


# ---------------------------------------------------------------- scoring
def logret(a, b):
    return math.log(a / b)


def daily_vol(closes, n=252):
    w = closes[-(n + 1):]
    r = [logret(w[i], w[i - 1]) for i in range(1, len(w))]
    return statistics.pstdev(r) if len(r) > 20 else 0.0


def dip_score(closes):
    """DIP SCORE 0-100. Each drop is divided by what is normal for THIS asset
    (z-score = log-return / (daily volatility * sqrt(days))). z of -3 or worse = full marks.
    Weights: 7-day 25%, 30-day 30%, 90-day 20%, distance from 52-week high 25%.
    The 7-day piece captures speed of the fall."""
    if len(closes) < 260 or min(closes[-253:]) <= 0:
        return None   # logs need positive prices (e.g. crude oil futures went negative in April 2020)
    last = closes[-1]
    vol = daily_vol(closes)
    if vol <= 0:
        return None
    z7 = logret(last, closes[-6]) / (vol * math.sqrt(5))
    z30 = logret(last, closes[-22]) / (vol * math.sqrt(21))
    z90 = logret(last, closes[-64]) / (vol * math.sqrt(63))
    hi = max(closes[-252:])
    zdd = logret(last, hi) / (vol * math.sqrt(63))
    c = lambda z: max(0.0, min(1.0, -z / 3.0))
    score = 100 * (0.25 * c(z7) + 0.30 * c(z30) + 0.20 * c(z90) + 0.25 * c(zdd))
    return {"score": round(score, 1),
            "ret1": round((last / closes[-2] - 1) * 100, 2),
            "ret7": round((last / closes[-6] - 1) * 100, 2),
            "ret30": round((last / closes[-22] - 1) * 100, 2),
            "ret90": round((last / closes[-64] - 1) * 100, 2),
            "dd52": round((last / hi - 1) * 100, 2), "vol": vol}


def sma(x, n):
    return sum(x[-n:]) / n


def quality_score(closes, vols, currency, has_volume):
    """QUALITY SCORE 0-100 (PRICE-BASED in this version, not company fundamentals).
    Trend (25): price above its 200-day average (partial credit within 10% below).
    Prior growth (25): return over the year BEFORE the last 3 months; 15%+ = full.
    Trend direction (15): 200-day average now above its level 63 days ago.
    Depth (15): 15 if drawdown shallower than 35%, 7 if shallower than 50%, else 0.
    Liquidity (20): average traded value of last 30 days above a floor; 12 if no volume (indices/FX)."""
    if len(closes) < 330:
        return None
    last = closes[-1]
    ma = sma(closes, 200)
    ma_old = sum(closes[-263:-63]) / 200
    trend = 25 if last >= ma else (10 if last >= 0.9 * ma else 0)
    prior = (closes[-64] / closes[-253] - 1) * 100
    growth = 25 * max(0.0, min(1.0, prior / 15.0))
    slope = 15 if ma > ma_old else 0
    dd = abs((last / max(closes[-252:]) - 1) * 100)
    depth = 15 if dd < 35 else (7 if dd < 50 else 0)
    if has_volume:
        tv = sum(c * v for c, v in zip(closes[-30:], vols[-30:])) / 30
        floor = 5e7 if currency == "INR" else 2e7
        liq = 20 if tv >= floor else (10 if tv >= floor / 5 else 0)
    else:
        liq = 12
    return round(trend + growth + slope + depth + liq, 1)


# ---------------------------------------------------------------- verdicts
def classify_cause(asset, ret30_bench, th):
    if asset["class"] in ("Index", "Commodity", "Currency"):
        return "Market-level move"
    if ret30_bench is None:
        return "Asset-specific (higher risk)"
    if ret30_bench <= th["market_wide_bench_30d"]:
        return "Market-wide"
    return "Asset-specific (higher risk)"


def verdict(dip, quality, cause, data_error, th):
    if data_error:
        return "Possible data error"
    if dip < th["dip_flag"]:
        return "No dip"
    if quality >= th["strong_quality"] and not cause.startswith("Asset-specific"):
        return "Strong candidate"
    if quality >= th["watch_quality"]:
        return "Watch"
    return "Avoid / falling knife"


def asset_detail(acfg, row, h, rows, assets_by_sym, th):
    """Facts computed from THIS asset's own prices, its benchmark and its peers (no fixed template text).
    'good_if' and 'risks' only appear when the numbers support them."""
    c = h["closes"]
    n, last = len(c), c[-1]
    name = acfg["name"]
    facts, good, risks = [], [], []
    ma200 = sma(c, 200)
    vs200 = (last / ma200 - 1) * 100
    win = c[-252:]
    hi, lo = max(win), min(win)
    pos = (last - lo) / (hi - lo) * 100 if hi > lo else 50.0
    since_hi = len(win) - 1 - win.index(hi)
    vol = daily_vol(c) * math.sqrt(252) * 100
    normal_month = vol * math.sqrt(21 / 252)
    mult = abs(row["ret30"]) / normal_month if normal_month else 0
    facts.append("Price is %.1f%% %s its 200-day average." % (abs(vs200), "above" if vs200 >= 0 else "below"))
    facts.append("It sits %.0f%% of the way up its 52-week range; the 52-week high was %d trading days ago." % (pos, since_hi))
    facts.append("It normally swings about %.0f%% a year; this 30-day fall of %.1f%% is %.1fx a typical one-month move." % (vol, abs(row["ret30"]), mult))
    rel = None
    bsym = acfg.get("bench")
    bh = assets_by_sym.get(bsym) if bsym else None
    if bh:
        rel = row["ret30"] - bh["ret30"]
        facts.append("Its benchmark (%s) moved %+.1f%% over the same 30 days, so %s is %.1f points %s." % (
            bh["name"], bh["ret30"], name, abs(rel), "worse" if rel < 0 else "better"))
    peers = [r for r in rows if r["class"] == row["class"] and r.get("tier") == row.get("tier")]
    down = [r for r in peers if r["ret30"] <= -8]
    breadth = 100 * len(down) / len(peers) if peers else 0
    facts.append("%d of %d %s assets in this scan are down 8%% or more over 30 days (%.0f%%): a %s move." % (
        len(down), len(peers), ((row.get("tier") + " ") if row.get("tier") else "") + row["class"], breadth, "broad" if breadth >= 30 else "narrow"))
    # own history: past times its 30-day return was at least this bad, and what followed
    r30 = row["ret30"] / 100
    last_i, outs = -99, []
    for i in range(22, n - 63):
        if i - last_i >= 21 and c[i] / c[i - 21] - 1 <= r30:
            outs.append((c[i + 63] / c[i] - 1) * 100)
            last_i = i
    own = None
    if len(outs) >= 3:
        pp = 100 * sum(1 for x in outs if x > 0) / len(outs)
        own = {"n": len(outs), "pct_positive": round(pp, 1), "median_pct": round(statistics.median(outs), 1)}
        facts.append("In its own past, after %d falls at least this deep, the next 63 trading days were positive %.0f%% of the time (median %+.1f%%)." % (
            len(outs), pp, own["median_pct"]))
    else:
        facts.append("Its own price history has too few comparable falls (%d) to learn from." % len(outs))
    if vs200 >= 0:
        good.append("Its long-term trend is still intact (above the 200-day average).")
    if breadth >= 30:
        good.append("The weakness is broad across similar assets, which often fades when the wider market steadies.")
    if rel is not None and rel >= -2:
        good.append("It is falling no faster than its benchmark, so there is no sign of a problem specific to it.")
    if own and own["pct_positive"] >= 60 and own["n"] >= 5:
        good.append("Its own past falls like this were usually followed by recovery.")
    if row["quality"] >= th["strong_quality"]:
        good.append("Quality score %.0f/100: liquidity, trend direction and prior growth look healthy." % row["quality"])
    if vs200 < 0:
        risks.append("It is below its 200-day average, so the longer-term trend is damaged.")
    if rel is not None and rel <= -5:
        risks.append("It is falling much faster than its benchmark, which points to something specific to %s." % name)
    if vol > 45:
        risks.append("High volatility (about %.0f%% a year): expect large swings both ways." % vol)
    if pos < 15:
        risks.append("It is near its 52-week low, with little recent price support below.")
    if own and own["pct_positive"] < 50:
        risks.append("Its own past falls like this were not reliably followed by recovery (%.0f%% positive)." % own["pct_positive"])
    if row.get("nav_premium_pct") is not None and row["nav_premium_pct"] > th["etf_premium_max_pct"]:
        risks.append("It trades %.1f%% above its NAV, so part of the price is a premium that can shrink." % row["nav_premium_pct"])
    risks += row["flags"]
    cls = row["class"]
    nxt = {"Stock (US)": "Read %s's latest quarterly results, any guidance change and analyst notes." % name,
           "Stock (India)": "Read %s's latest quarterly results, management commentary and exchange filings." % name,
           "Crypto": "Check exchange, network and regulatory news for %s, and whether trading volume is holding up." % name,
           "ETF": "Compare the market price with the NAV and check whether the underlying market was open when it fell.",
           "Index": "Check which sectors and heavyweights are driving %s lower." % name,
           "Commodity": "Check supply, demand and inventory reports and the US dollar for %s." % name}.get(cls, "Check recent news and confirm the price on a second source.")
    return {"facts": facts, "good_if": good or ["Nothing in the price data clearly supports recovery yet."],
            "risks": risks or ["No specific warning signs in the price data; dips can still continue."],
            "check_next": nxt, "own_history": own, "breadth_pct": round(breadth, 1),
            "relative_to_benchmark_pts": round(rel, 1) if rel is not None else None,
            "approach": "If you decide to act, consider staging purchases over weeks and sizing so a further 20-30% fall would not hurt you. Not personal advice."}


def encode_history(hist, today, keep=None):
    """Compact price history for the app's charts: ~3 years weekly + 1 year daily, dates delta-coded
    (days since 1970), plus the 200-day average for the daily part. Decoded in docs/index.html."""
    from datetime import date as _d
    def r(x):
        return round(x, 4 if x < 10 else (2 if x < 1000 else 1))
    series = {}
    for sym, h in hist.items():
        d, c = h["dates"], h["closes"]
        if len(c) < 60 or (keep is not None and sym not in keep):
            continue
        nd = min(252, len(c))
        older = range(max(0, len(c) - nd - 780), len(c) - nd, 5)
        dates = [d[i] for i in older] + d[-nd:]
        closes = [c[i] for i in older] + c[-nd:]
        days = [(datetime.strptime(x, "%Y-%m-%d").date() - _d(1970, 1, 1)).days for x in dates]
        deltas = [days[0]] + [days[i] - days[i - 1] for i in range(1, len(days))]
        ma = [r(sum(c[j - 199:j + 1]) / 200) if j >= 199 else None for j in range(len(c) - nd, len(c))]
        series[sym] = {"dd": deltas, "c": [r(x) for x in closes], "ma": ma, "nd": nd}
    return {"generated_date": today, "series": series}


def asset_stats(h, bench_h, today):
    """Key statistics computed from our own price data (last COMPLETED session, so partial days do not distort volume)."""
    c, v = h["closes"], h["vols"]
    hi_, lo_, op_ = h.get("highs") or c, h.get("lows") or c, h.get("opens") or c
    j = max(i for i, d in enumerate(h["dates"]) if d < today) if any(d < today for d in h["dates"]) else len(c) - 1
    win = c[max(0, len(c) - 252):]
    st = {"d": h["dates"][j], "o": round(op_[j], 4), "h": round(hi_[j], 4), "l": round(lo_[j], 4), "hi52": round(max(win), 4), "lo52": round(min(win), 4)}
    prev = [x for x in v[max(0, j - 30):j] if x]
    if v[j] and len(prev) >= 10:
        avg = sum(prev) / len(prev)
        st.update(v=round(v[j]), va=round(avg), vr=round(v[j] / avg, 2))
    st["vol"] = round(daily_vol(c) * math.sqrt(252) * 100, 1)
    peak, mdd = win[0], 0.0
    for x in win:
        peak = max(peak, x)
        mdd = min(mdd, x / peak - 1)
    st["mdd"] = round(mdd * 100, 1)
    st["r1y"] = round((c[-1] / c[-253] - 1) * 100, 1) if len(c) > 253 else None
    first = next((c[i] for i, d in enumerate(h["dates"]) if d.startswith(h["dates"][-1][:4])), None)
    st["ytd"] = round((c[-1] / first - 1) * 100, 1) if first else None
    if bench_h:
        bd = dict(zip(bench_h["dates"][-260:], bench_h["closes"][-260:]))
        xs, ys, prev_d = [], [], None
        for d, x in zip(h["dates"][-260:], c[-260:]):
            if d in bd and prev_d is not None:
                xs.append(x / prev_d[0] - 1)
                ys.append(bd[d] / prev_d[1] - 1)
            prev_d = (x, bd[d]) if d in bd else None
        if len(xs) >= 100:
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            var = sum((y - my) ** 2 for y in ys)
            if var > 0:
                st["beta"] = round(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / var, 2)
    if any(v[-30:]):
        st["tv"] = round(sum(a * b for a, b in zip(c[-30:], v[-30:])) / 30)
    return st


def build_peers(rows, hist, k=6):
    """For each dumped asset: the assets of the same class whose daily moves correlate most with it over the last year (not a recommendation)."""
    rets = {}
    for r in rows:
        h = hist.get(r["symbol"])
        if h and len(h["closes"]) > 130:
            d, c = h["dates"][-260:], h["closes"][-260:]
            rets[r["symbol"]] = {d[i]: c[i] / c[i - 1] - 1 for i in range(1, len(c)) if c[i - 1] > 0}
    def corr(x, y):
        common = [d for d in x if d in y]
        if len(common) < 120:
            return None
        a, b = [x[d] for d in common], [y[d] for d in common]
        ma, mb = sum(a) / len(a), sum(b) / len(b)
        sa = math.sqrt(sum((i - ma) ** 2 for i in a))
        sb = math.sqrt(sum((i - mb) ** 2 for i in b))
        return sum((i - ma) * (j - mb) for i, j in zip(a, b)) / (sa * sb) if sa and sb else None
    out = {}
    for r in rows:
        if r["verdict"] == "No dip" or r["symbol"] not in rets:
            continue
        cands = []
        for p in rows:
            if p["symbol"] != r["symbol"] and p["class"] == r["class"] and p["symbol"] in rets:
                cc = corr(rets[r["symbol"]], rets[p["symbol"]])
                if cc is not None:
                    cands.append((cc, p))
        cands.sort(key=lambda t: -t[0])
        out[r["symbol"]] = [{"symbol": p["symbol"], "name": p["name"], "corr": round(cc, 2), "ret30": p["ret30"]} for cc, p in cands[:k]]
    return out


def by_sym_names(by_sym, amap):
    """Rows keyed by symbol, each carrying its display name (used to describe benchmarks)."""
    return {k: dict(v, name=amap[k]["name"]) for k, v in by_sym.items()}


# ---------------------------------------------------------------- price checks
def check_price(a, hist, stooq_cache, cg_prices, th):
    """Compare with a second independent source. Never silently picks one."""
    tol = th["price_mismatch_pct"]
    try:
        if a.get("stooq"):
            if a["stooq"] not in stooq_cache:
                stooq_cache[a["stooq"]] = fetch_stooq_last(a["stooq"])
            res = stooq_cache[a["stooq"]]
            if res:
                d, c = res
                if d in hist["dates"]:
                    y = hist["closes"][hist["dates"].index(d)]
                    diff = (y / c - 1) * 100
                    return {"status": "ok" if abs(diff) <= tol else "mismatch",
                            "other_source": "Stooq", "other": c, "date": d, "diff_pct": round(diff, 2)}
        if a.get("cg") and a["cg"] in cg_prices:
            c = cg_prices[a["cg"]]["usd"]
            y = hist["live"] or hist["closes"][-1]
            diff = (y / c - 1) * 100
            return {"status": "ok" if abs(diff) <= tol else "mismatch",
                    "other_source": "CoinGecko", "other": c, "date": "live", "diff_pct": round(diff, 2)}
    except Exception as e:
        ERRORS.append("price check %s: %s" % (a["symbol"], e))
    return {"status": "single source"}


# ---------------------------------------------------------------- backtest
def backtest(series, cfg):
    """For each asset and every N days: compute the scores using ONLY data up to that day
    (no look-ahead). A signal = dip >= flag and quality >= strong threshold. Then record
    the forward return at 63/126/252 trading days (minus round-trip cost) and compare with
    the average forward return of ALL sampled days for the same assets (buy-and-hold proxy).
    Taxes are not modelled. Cause (market-wide vs specific) is not used here."""
    th, bt = cfg["thresholds"], cfg["backtest"]
    H, step, cool, cost = bt["horizons"], bt["check_every_days"], bt["cooldown_days"], bt["round_trip_cost_pct"]
    sig = {h: [] for h in H}
    base = {h: [] for h in H}
    fell = []
    count = 0
    for closes, vols, cur, hv in series:
        last_sig = -10 ** 9
        for i in range(330, len(closes) - 1, step):
            if closes[i] <= 0:
                continue
            c = closes[: i + 1]
            for h in H:
                if i + h < len(closes):
                    base[h].append((closes[i + h] / closes[i] - 1) * 100)
            if i - last_sig < cool:
                continue
            d = dip_score(c)
            if not d or d["score"] < th["dip_flag"]:
                continue
            q = quality_score(c, vols[: i + 1], cur, hv)
            if q is None or q < th["strong_quality"]:
                continue
            last_sig = i
            count += 1
            for h in H:
                if i + h < len(closes):
                    sig[h].append((closes[i + h] / closes[i] - 1) * 100 - cost)
            fwd = closes[i + 1: i + 64]
            if fwd:
                fell.append(min(fwd) < closes[i] * 0.9)
    out = {"signals": count, "assumptions": "No look-ahead; cost %.1f%% round trip; taxes not modelled; "
           "cause (market-wide vs specific) not used; survivorship bias (today's constituents only)." % cost,
           "_pool": sig[H[0]],
           "kept_falling_10pct_within_63d": round(100 * sum(fell) / len(fell), 1) if fell else None,
           "horizons": {}}
    for h in H:
        s, b = sig[h], base[h]
        out["horizons"][str(h)] = {
            "n": len(s),
            "signal_mean_pct": round(statistics.mean(s), 2) if s else None,
            "signal_median_pct": round(statistics.median(s), 2) if s else None,
            "signal_pct_negative": round(100 * sum(1 for x in s if x < 0) / len(s), 1) if s else None,
            "all_days_mean_pct": round(statistics.mean(b), 2) if b else None}
    return out


# ---------------------------------------------------------------- main
def main():
    cfg = json.load(open(os.path.join(HERE, "config.json")))
    th = cfg["thresholds"]
    hist = fetch_all(cfg)

    fx = hist.get("INR=X")
    usdinr = fx["live"] or fx["closes"][-1] if fx else None
    fx_date = fx["dates"][-1] if fx else None

    navs = {}
    isins = [a["isin"] for a in cfg["assets"] if a.get("isin")]
    try:
        navs = parse_amfi(http("https://www.amfiindia.com/spages/NAVAll.txt", timeout=60), isins)
    except Exception as e:
        ERRORS.append("AMFI: %s" % e)

    cg_ids = [a["cg"] for a in cfg["assets"] if a.get("cg")]
    cg_prices = {}
    try:
        cg_prices = fetch_coingecko(cg_ids)
    except Exception as e:
        ERRORS.append("CoinGecko: %s" % e)

    stooq_cache = {}
    ret30 = {}
    for s, h in hist.items():
        if len(h["closes"]) > 22:
            ret30[s] = (h["closes"][-1] / h["closes"][-22] - 1) * 100

    assets, series = [], []
    for a in cfg["assets"]:
        h = hist.get(a["symbol"])
        if not h:
            continue
        has_vol = a["class"] not in ("Index", "Currency", "Commodity") and sum(h["vols"][-30:]) > 0
        d = dip_score(h["closes"])
        q = quality_score(h["closes"], h["vols"], h["currency"], has_vol)
        if d is None or q is None:
            ERRORS.append("%s: not enough history" % a["symbol"])
            continue
        series.append((h["closes"], h["vols"], h["currency"], has_vol))
        flags = []
        prem = None
        if a.get("isin") and a["isin"] in navs:
            n = navs[a["isin"]]
            prem = round((h["closes"][-1] / n["nav"] - 1) * 100, 2)
            if prem > th["etf_premium_max_pct"]:
                q = max(0, q - 20)
                flags.append("Trades %.1f%% above NAV (NAV date %s): overpriced vs holdings" % (prem, n["date"]))
        last30 = h["closes"][-30:]
        data_err = (a["class"] != "Crypto" and
                    any(last30[i] / last30[i - 1] - 1 < -th["data_error_daily_drop_pct"] / 100
                        for i in range(1, len(last30))))
        pc = check_price(a, h, stooq_cache, cg_prices, th)
        if pc["status"] == "mismatch":
            data_err = True
            flags.append("Price sources disagree by %.1f%%" % pc["diff_pct"])
        if data_err and not flags:
            flags.append("Single-day drop over %d%%: check for split or bad data" % th["data_error_daily_drop_pct"])
        cause = classify_cause(a, ret30.get(a.get("bench")) if a.get("bench") else None, th)
        v = verdict(d["score"], q, cause, data_err, th)
        row = {"symbol": a["symbol"], "name": a["name"], "class": a["class"], "currency": h["currency"],
               "price": round(h["closes"][-1], 4), "price_date": h["dates"][-1],
               "ret1": d["ret1"], "ret7": d["ret7"], "ret30": d["ret30"], "ret90": d["ret90"], "dd52": d["dd52"],
               "dip": d["score"], "quality": q, "cause": cause, "verdict": v,
               "price_check": pc, "flags": flags, "nav_premium_pct": prem, "tier": a.get("tier"), "source": h.get("source", "Yahoo Finance"),
               "spark": [round(x, 4) for x in h["closes"][-45:]]}
        if h["currency"] == "USD" and usdinr and a["class"] not in ("Index", "Currency"):
            row["price_inr"] = round(row["price"] * usdinr, 2)
            row["fx_date"] = fx_date
        assets.append(row)

    by_sym = {r["symbol"]: r for r in assets}
    amap = {a["symbol"]: a for a in cfg["assets"]}
    today_s = datetime.now(timezone.utc).date().isoformat()
    for r in assets:
        try:
            bsym = amap[r["symbol"]].get("bench")
            r["stats"] = asset_stats(hist[r["symbol"]], hist.get(bsym) if bsym else None, today_s)
        except Exception as e:
            ERRORS.append("stats %s: %s" % (r["symbol"], e))
    named = by_sym_names(by_sym, amap)
    try:
        peers = build_peers(assets, hist)
    except Exception as e:
        peers = {}
        ERRORS.append("peers: %s" % e)
    for r in assets:
        if r["verdict"] != "No dip":   # detail is computed only for dumped assets (keeps latest.json small with 600+ assets)
            try:
                r["detail"] = asset_detail(amap[r["symbol"]], r, hist[r["symbol"]], assets, named, th)
                r["detail"]["peers"] = peers.get(r["symbol"], [])
            except Exception as e:
                ERRORS.append("detail %s: %s" % (r["symbol"], e))

    bt, pool = {}, []
    try:
        bt = backtest(series, cfg)
        pool = bt.pop("_pool", [])
    except Exception as e:
        ERRORS.append("backtest: %s" % e)

    now = datetime.now(timezone.utc)
    docs = os.path.join(HERE, "docs")
    os.makedirs(docs, exist_ok=True)
    try:
        sigs0, _ = ledger.replay(ledger.Ledger(os.path.join(docs, "ledger.jsonl")).events)
    except Exception:
        sigs0 = {}
    open_syms = [x["original"]["symbol"] for x in sigs0.values() if x["status"] != "CLOSED"]
    res_out = {}
    try:
        res_out = engine.research_stage(cfg, assets, cfg["assets"], open_syms, ERRORS)
    except Exception as e:
        ERRORS.append("research stage: %s" % e)
    try:
        engine.about_stage(cfg, assets, res_out, ERRORS, today_s)
    except Exception as e:
        ERRORS.append("about stage: %s" % e)
    sig_out = {}
    try:
        sig_out = engine.signals_stage(cfg, hist, assets, res_out, pool, now, ERRORS)
    except Exception as e:
        ERRORS.append("signals stage: %s" % e)
    for r in assets:
        if r["symbol"] in res_out:
            r["has_research"] = True

    out = {"generated_at": now.isoformat(timespec="seconds"),
           "fx": {"usdinr": usdinr, "date": fx_date}, "thresholds": th, "assets": assets, "backtest": bt,
           "errors": ERRORS,
           "notes": ["Quality score is price-based (no company fundamentals).",
                     "Reasons for a dip come from keyword reading of headlines and posts; open the links to verify.",
                     "Everything here means 'worth researching', not a buy or sell instruction."]}
    for name, obj in (("latest.json", out), ("research.json", res_out), ("signals.json", sig_out)):
        with open(os.path.join(docs, name), "w") as f:
            json.dump(obj, f, separators=(",", ":"))
    # chart history is rewritten at most once a day (keeps the repo small)
    hpath = os.path.join(docs, "history.json")
    today = now.date().isoformat()
    try:
        fresh = os.path.exists(hpath) and json.load(open(hpath)).get("generated_date") == today
    except Exception:
        fresh = False
    if not fresh:
        try:
            with open(hpath, "w") as f:
                core = {r["symbol"] for r in assets if r["verdict"] != "No dip" or r["class"] in ("Index", "Commodity", "Currency", "ETF")
                        or (r["class"] == "Crypto" and r["tier"] in ("Major", "Large"))
                        or (r["class"].startswith("Stock") and r["tier"] in ("Blue chip", "Large cap"))}
                json.dump(encode_history(hist, today, core), f, separators=(",", ":"))
        except Exception as e:
            ERRORS.append("history: %s" % e)
    print("assets:", len(assets), "errors:", len(ERRORS))
    for e in ERRORS[:20]:
        print(" -", e)


if __name__ == "__main__":
    main()
