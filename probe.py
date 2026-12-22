
"""Provider probe: checks, FROM GITHUB'S SERVERS, which free data sources actually respond and return usable data.

Why: many free providers block cloud/US IPs, need keys, or change behaviour. Documentation cannot tell us what works
from a GitHub Actions runner, so this tests it for real. It only reads tiny samples (a few rows), makes at most ~35
requests, and never stores third-party data. Results go to the Actions run summary and docs/provider_health.json.
Optional secrets (leave unset to skip those tests): STOOQ_API_KEY, FRED_API_KEY, COINGECKO_DEMO_KEY, GEMINI_API_KEY, SEC_USER_AGENT.
"""
import io, json, os, sys, time, zipfile
import urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

UA = {"User-Agent": "Mozilla/5.0 (DipRadar personal research probe)", "Accept": "*/*"}

def fetch(url, headers=None, data=None, timeout=25):
    """Returns (status, body_bytes, content_type, ms, error)."""
    h = dict(UA)
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h, data=data, method="POST" if data is not None else "GET")
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(400000)
            return r.status, body, r.headers.get("Content-Type", ""), int((time.time() - t) * 1000), None
    except urllib.error.HTTPError as e:
        try:
            body = e.read(2000)
        except Exception:
            body = b""
        return e.code, body, e.headers.get("Content-Type", "") if e.headers else "", int((time.time() - t) * 1000), "HTTP %d" % e.code
    except Exception as e:
        return None, b"", "", int((time.time() - t) * 1000), str(e)[:80]

# ---- validators: return (ok, note)
def v_json_key(*path):
    def f(body):
        d = json.loads(body.decode("utf-8", "replace"))
        for p in path:
            d = d[p]
        return (bool(d), "found %s" % "/".join(map(str, path)))
    return f

def v_csv_header(prefix):
    def f(body):
        t = body.decode("utf-8", "replace")
        n = max(0, t.count("\n") - 1)
        return (t.lstrip().lower().startswith(prefix.lower()) and n >= 1, "%d rows" % n if t.lstrip().lower().startswith(prefix.lower()) else "not CSV: " + t[:50].replace("\n", " "))
    return f

def v_zip(body):
    ok = body[:2] == b"PK"
    if ok:
        try:
            z = zipfile.ZipFile(io.BytesIO(body))
            return True, "zip with %s" % z.namelist()[0]
        except Exception:
            return True, "zip (truncated sample)"
    return False, "not a zip: " + body[:60].decode("utf-8", "replace").replace("\n", " ")

def v_text(min_len, needle=None):
    def f(body):
        t = body.decode("utf-8", "replace")
        return (len(t) >= min_len and (needle is None or needle in t), "%d chars" % len(t))
    return f

def v_inr(body):
    d = json.loads(body.decode("utf-8", "replace"))
    s = json.dumps(d)
    return ("INR" in s.upper() or "inr" in s, "contains INR")

def recent_weekdays(n=6):
    d, out = datetime.now(timezone.utc).date() - timedelta(days=2), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return out

def build_tests(env):
    T = []
    add = lambda *a, **k: T.append(dict(zip(("id", "provider", "assets", "url", "check"), a), **k))
    add("yahoo_chart", "Yahoo Finance (current source)", "everything today", "https://query1.finance.yahoo.com/v8/finance/chart/AAPL?range=5d&interval=1d", v_json_key("chart", "result"))
    add("stooq_nokey", "Stooq (no key)", "US stocks, indices, FX, metals", "https://stooq.com/q/d/l/?s=aapl.us&i=d", v_csv_header("Date,Open"))
    if env.get("STOOQ_API_KEY"):
        k = env["STOOQ_API_KEY"]
        add("stooq_key_us", "Stooq (free key)", "US stocks", "https://stooq.com/q/d/l/?s=aapl.us&i=d&apikey=" + k, v_csv_header("Date,Open"))
        add("stooq_key_index", "Stooq (free key)", "S&P 500 index", "https://stooq.com/q/d/l/?s=%5Espx&i=d&apikey=" + k, v_csv_header("Date,Open"))
        add("stooq_key_gold", "Stooq (free key)", "gold spot XAUUSD", "https://stooq.com/q/d/l/?s=xauusd&i=d&apikey=" + k, v_csv_header("Date,Open"))
    else:
        add("stooq_key", "Stooq (free key)", "US stocks, indices, metals", None, None, skip="no STOOQ_API_KEY secret")
    for d in recent_weekdays(5):
        ds = d.strftime("%Y%m%d")
        add("nse_udiff_" + ds, "NSE archives: CM bhavcopy (UDiFF)", "all NSE equities/ETFs daily OHLCV",
            "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_%s_F_0000.csv.zip" % ds, v_zip, group="nse_udiff")
    d0 = recent_weekdays(1)[0]
    add("nse_ind_close", "NSE archives: all-index closes", "Nifty 50/Next 50/Midcap, India VIX",
        "https://nsearchives.nseindia.com/content/indices/ind_close_all_%s.csv" % d0.strftime("%d%m%Y"), v_csv_header("Index Name"))
    add("niftyindices_hist", "niftyindices.com historical (POST)", "Nifty index history",
        "https://niftyindices.com/Backpage.aspx/getHistoricaldatatabletoString", v_text(20, "HistoricalDate"),
        post=json.dumps({"cinfo": json.dumps({"name": "NIFTY 50", "startDate": "01-Dec-2025", "endDate": "10-Dec-2025", "indexName": "NIFTY 50"})}).encode(),
        headers={"Content-Type": "application/json; charset=UTF-8", "Referer": "https://niftyindices.com/reports/historical-data"})
    add("bse_bhavcopy", "BSE: CM bhavcopy", "BSE equities daily",
        "https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_%s_F_0000.CSV" % d0.strftime("%Y%m%d"), v_csv_header("TradDt"))
    add("amfi_nav", "AMFI NAV file", "mutual fund / ETF official NAV", "https://www.amfiindia.com/spages/NAVAll.txt", v_text(5000, "Scheme"))
    ds = (datetime.now(timezone.utc).date() - timedelta(days=2)).isoformat()
    add("binance_vision_daily", "Binance Vision (static files)", "major crypto daily OHLCV, spot",
        "https://data.binance.vision/data/spot/daily/klines/BTCUSDT/1d/BTCUSDT-1d-%s.zip" % ds, v_zip)
    add("binance_data_api", "data-api.binance.vision (REST)", "major crypto klines",
        "https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1d&limit=3", lambda b: (b.strip().startswith(b"[["), "klines list"))
    add("binance_main_api", "api.binance.com (expected blocked from US)", "crypto", "https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1d&limit=3",
        lambda b: (b.strip().startswith(b"[["), "klines list"))
    add("coingecko_keyless", "CoinGecko (keyless)", "crypto market cap, volume", "https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&per_page=3&page=1", v_json_key(0, "market_cap"))
    if env.get("COINGECKO_DEMO_KEY"):
        add("coingecko_demo", "CoinGecko (free Demo key)", "crypto market cap, volume", "https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&per_page=3&page=1",
            v_json_key(0, "market_cap"), headers={"x-cg-demo-api-key": env["COINGECKO_DEMO_KEY"]})
    else:
        add("coingecko_demo", "CoinGecko (free Demo key)", "crypto market cap, volume", None, None, skip="no COINGECKO_DEMO_KEY secret")
    add("dexscreener", "DexScreener", "DEX pairs: price, liquidity, volume", "https://api.dexscreener.com/latest/dex/search?q=SOL%20USDC", v_json_key("pairs"))
    add("geckoterminal", "GeckoTerminal", "DEX pools + pool OHLCV (Solana)", "https://api.geckoterminal.com/api/v2/networks/solana/trending_pools", v_json_key("data"))
    ua = env.get("SEC_USER_AGENT") or "DipRadar personal research probe (contact not configured)"
    add("google_news_publishers", "Google News RSS, publisher-restricted", "Bloomberg/Reuters/Motley Fool etc. headlines",
        "https://news.google.com/rss/search?q=Pfizer+stock+%28site%3Abloomberg.com+OR+site%3Areuters.com+OR+site%3Afool.com%29+when%3A14d&hl=en-US&gl=US&ceid=US%3Aen",
        v_text(300, "<item>"))
    add("sec_tickers", "SEC EDGAR ticker map", "US ticker to CIK", "https://www.sec.gov/files/company_tickers.json", v_text(1000, "PFE"), headers={"User-Agent": ua})
    add("sec_submissions", "SEC EDGAR filings (Pfizer)", "official filings, 8-K items", "https://data.sec.gov/submissions/CIK0000078003.json",
        v_json_key("filings", "recent", "form"), headers={"User-Agent": ua})
    add("seekingalpha_feed", "Seeking Alpha symbol RSS", "per-stock news and analysis headlines", "https://seekingalpha.com/api/sa/combined/PFE.xml", v_text(300, "<item>"))
    add("wikipedia_summary", "Wikipedia page summary", "About text (CC BY-SA)", "https://en.wikipedia.org/api/rest_v1/page/summary/Pfizer",
        v_json_key("extract"), headers={"User-Agent": ua})
    if env.get("GEMINI_API_KEY"):
        model = env.get("GEMINI_MODEL") or "gemini-flash-latest"
        add("gemini_free", "Gemini API (free key)", "AI summaries", "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % model,
            v_json_key("candidates"), post=json.dumps({"contents": [{"parts": [{"text": "Reply with the single word OK."}]}]}).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": env["GEMINI_API_KEY"]},
            timeout=60)
    else:
        add("gemini_free", "Gemini API (free key)", "AI summaries", None, None, skip="no GEMINI_API_KEY secret")
    add("frankfurter_v2", "Frankfurter v2 (ECB etc.)", "FX reference rates", "https://api.frankfurter.dev/v2/rates?base=usd&quotes=inr", v_inr)
    add("frankfurter_v1_series", "Frankfurter v1 time series", "FX daily history", "https://api.frankfurter.dev/v1/2025-01-02..2025-01-10?base=USD&symbols=INR", v_inr)
    if env.get("FRED_API_KEY"):
        for sid, what in (("DCOILWTICO", "WTI crude (daily)"), ("DCOILBRENTEU", "Brent crude (daily)"), ("DHHNGSP", "natural gas (daily)"),
                          ("VIXCLS", "VIX (daily)"), ("SP500", "S&P 500 (daily)"), ("NASDAQ100", "Nasdaq 100 (daily)"), ("PCOPPUSDM", "copper (monthly)")):
            add("fred_" + sid, "FRED " + sid, what, "https://api.stlouisfed.org/fred/series/observations?series_id=%s&api_key=%s&file_type=json&sort_order=desc&limit=3" % (sid, env["FRED_API_KEY"]),
                v_json_key("observations"))
    else:
        add("fred", "FRED", "WTI, Brent, gas, VIX, indices", None, None, skip="no FRED_API_KEY secret")
    return T

def run_tests(tests, fetcher=fetch):
    out = []
    for t in tests:
        r = {"id": t["id"], "provider": t["provider"], "assets": t["assets"], "group": t.get("group")}
        if t.get("skip"):
            r.update(result="SKIPPED", note=t["skip"], status=None, ms=None)
            out.append(r)
            continue
        status, body, ctype, ms, err = fetcher(
            t["url"], t.get("headers"), t.get("post"),
            timeout=t.get("timeout", 25)
        )
        r.update(status=status, ms=ms)
        if status == 200:
            try:
                ok, note = t["check"](body)
                r.update(result="OK" if ok else "BAD DATA", note=note)
            except Exception as e:
                r.update(result="BAD DATA", note="parse error: %s" % str(e)[:60])
        else:
            hint = body[:120].decode("utf-8", "replace").replace("\n", " ") if body else ""
            r.update(result="FAILED", note=(err or "") + (" " + hint if hint else ""))
        out.append(r)
        time.sleep(1.2)   # be polite: well under every provider's limits
    return out

def summarise(results):
    """Collapses the 5 NSE date probes into one line (any success = ok) and renders a compact table."""
    rows, nse = [], [r for r in results if r.get("group") == "nse_udiff"]
    for r in results:
        if r.get("group") == "nse_udiff":
            continue
        rows.append(r)
    if nse:
        good = [r for r in nse if r["result"] == "OK"]
        pick = good[0] if good else nse[0]
        rows.insert(0, dict(pick, id="nse_udiff", note="%d of %d recent dates worked; %s" % (len(good), len(nse), pick["note"]), result="OK" if good else pick["result"]))
    return rows

def to_markdown(rows, when):
    icon = {"OK": "✅", "FAILED": "❌", "BAD DATA": "⚠️", "SKIPPED": "⏭️"}
    lines = ["## Dip Radar provider probe", "Run at %s (UTC) from a GitHub-hosted runner." % when, "",
             "| | Provider | HTTP | ms | Note |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append("| %s | %s | %s | %s | %s |" % (icon.get(r["result"], "?"), r["provider"], r.get("status") or "-", r.get("ms") or "-", (r.get("note") or "").replace("|", "/")[:90]))
    ok = sum(1 for r in rows if r["result"] == "OK")
    lines += ["", "**%d of %d probes OK** (skipped probes need an optional free key stored as a GitHub secret)." % (ok, len(rows))]
    return "\n".join(lines)

def main():
    env = os.environ
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    rows = summarise(run_tests(build_tests(env)))
    md = to_markdown(rows, when)
    print(md)
    if env.get("GITHUB_STEP_SUMMARY"):
        with open(env["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(md + "\n")
    os.makedirs("docs", exist_ok=True)
    with open("docs/provider_health.json", "w") as f:
        json.dump({"generated_at": when, "results": rows}, f, separators=(",", ":"))

if __name__ == "__main__":
    main()
