"""Signal engine (rules-v1): levels, assessment, monitoring, reviews and performance metrics.

HONEST LIMITS
- "AI" here is a documented rule engine (engine=rules-v1). An optional LLM only summarises headlines.
  Confidence is a weighted score of the inputs, NOT a probability of profit, until calibration (below) shows otherwise.
- Paper trading only. No automatic trading. Stops are not guaranteed to fill at their price.
- Daily bars only: if a stop and a target are both inside one bar, the order cannot be known, so the outcome is
  marked AMBIGUOUS and counted at the stop (worst case)."""
import hashlib, json, math, statistics
from datetime import datetime, timedelta, timezone

import ledger as L


# ------------------------------------------------------------ helpers
def atr(highs, lows, closes, n=14):
    trs = []
    for i in range(len(closes) - n, len(closes)):
        trs.append(max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1])))
    return sum(trs) / n


def config_hash(s):
    return hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()[:10]


def bars_of(h):
    hi = h.get("highs") or h["closes"]
    lo = h.get("lows") or h["closes"]
    op = h.get("opens") or h["closes"]
    return [{"date": d, "o": op[i], "h": hi[i], "l": lo[i], "c": h["closes"][i]} for i, d in enumerate(h["dates"])]


def completed(h, today):
    """Only fully finished daily bars (date before today, UTC) are used for stops/targets/levels."""
    n = sum(1 for d in h["dates"] if d < today)
    out = {k: (v[:n] if isinstance(v, list) else v) for k, v in h.items()}
    for k in ("highs", "lows", "opens"):
        if not out.get(k):
            out[k] = out["closes"]
    return out


def stabilising(lows):
    """No new 10-day low in the last 3 sessions (a basic confirmation that the fall has paused)."""
    return len(lows) >= 12 and min(lows[-3:]) > min(lows[-10:-3])


def regime(asset, hist, s):
    sym = asset["symbol"]
    bench = asset.get("bench") or ("^NSEI" if sym.endswith(".NS") else "^GSPC")
    score, txt = 60, "benchmark data unavailable"
    b = hist.get(bench)
    if b and len(b["closes"]) > 200:
        above = b["closes"][-1] >= sum(b["closes"][-200:]) / 200
        score = 100 if above else 40
        txt = "%s is %s its 200-day average" % (bench, "above" if above else "below")
    v = hist.get("^VIX")
    if v and v["closes"][-1] > s["vix_stress"]:
        score = max(0, score - 20)
        txt += "; VIX %.0f signals market stress" % v["closes"][-1]
    return score, txt


# ------------------------------------------------------------ levels
def build_levels(h, s):
    c, hi, lo = h["closes"], h["highs"], h["lows"]
    if len(c) < 60:
        return None, "not enough price history"
    a = atr(hi, lo, c, s["atr_period"])
    price = c[-1]
    if a <= 0:
        return None, "zero volatility data"
    entry = price - s["entry_pullback_atr"] * a
    swing = min(lo[-20:])
    stop = min(entry - s["stop_atr_mult"] * a, swing - 0.25 * a)
    risk = entry - stop
    if stop <= 0 or risk <= 0:
        return None, "no valid stop level"
    risk_pct = risk / entry * 100
    if risk_pct > s["max_risk_pct"]:
        return None, "stop would risk %.1f%% of entry (limit %.0f%%): risk/reward unattractive" % (risk_pct, s["max_risk_pct"])
    top = max(hi[-252:])
    if top <= entry:
        return None, "no room to recover to the 52-week high"
    t1 = entry + 0.5 * (top - entry)
    t2 = top
    rr1, rr2 = (t1 - entry) / risk, (t2 - entry) / risk
    if rr1 < s["min_rr_t1"]:
        return None, "risk/reward to first target only %.2f (minimum %.1f)" % (rr1, s["min_rr_t1"])
    pos = min(s["max_position_pct"], s["risk_per_trade_pct"] / risk_pct * 100)
    r = lambda x: round(x, 4)
    return {"ref_price": r(price), "entry_limit": r(entry), "entry_zone": [r(entry), r(price)], "stop": r(stop), "t1": r(t1),
            "t2": r(t2), "atr": r(a), "risk_pct": round(risk_pct, 2), "pot_t1_pct": round((t1 / entry - 1) * 100, 2),
            "pot_t2_pct": round((t2 / entry - 1) * 100, 2), "rr_t1": round(rr1, 2), "rr_t2": round(rr2, 2),
            "position_pct": round(pos, 1), "stop_type": "volatility-adjusted (2 ATR) or below 20-day low, whichever is lower",
            "target_basis": "T1 = half way back to the 52-week high, T2 = the 52-week high"}, None


# ------------------------------------------------------------ assessment
def research_score(res):
    if not res or not res.get("available"):
        return 50, False
    p, c = len(res["pros"]), len(res["cons"])
    return max(0, min(100, 50 + 50 * (p - c) / (p + c + 1))), True


def assess(a, row, h, res, hes, s, hist):
    """Returns an assessment dict for a flagged asset: BUY / WATCH / NO TRADE."""
    block, missing, ok_notes = [], [], []
    lv, rej = build_levels(h, s)
    if rej:
        block.append(rej)
    if row["verdict"] == "Avoid / falling knife":
        block.append("quality too weak after the fall")
    if row["verdict"] == "Possible data error":
        block.append("price data looks unreliable")
    if row["price_check"]["status"] == "mismatch":
        block.append("price sources disagree")
    if res and res["why"]["red_flags"]:
        block.append("red-flag news: " + ", ".join(res["why"]["red_flags"]))
    if row["verdict"] == "Watch":
        missing.append("verdict is Watch (asset-specific dip or middling quality)")
    if row["dip"] < s["min_dip"]:
        missing.append("dip score %.0f is below the %d needed" % (row["dip"], s["min_dip"]))
    if row["quality"] < s["min_quality"]:
        missing.append("quality score %.0f is below the %d needed" % (row["quality"], s["min_quality"]))
    if len(h["closes"]) > 12 and not stabilising(h["lows"]):
        missing.append("still making new lows (no sign the fall has paused)")
    if hes["n"] < s["min_hist_samples"]:
        missing.append("only %d historical analogues (need %d)" % (hes["n"], s["min_hist_samples"]))
    elif hes["score"] < s["min_hist_entry_score"]:
        missing.append("past similar setups were positive only %.0f%% of the time" % hes["score"])
    rs, have_res = research_score(res)
    if s["require_research"] and not have_res:
        missing.append("no news/research coverage found to confirm")
    rg, rtxt = regime(a, hist, s)
    comp = {"dip": row["dip"], "quality": row["quality"], "historical_entry": round(hes["score"], 1), "regime": rg,
            "research": round(rs, 1)}
    conf = 0.2 * comp["dip"] + 0.25 * comp["quality"] + 0.25 * comp["historical_entry"] + 0.1 * rg + 0.2 * rs
    if not have_res:
        conf = min(conf, 70)
    conf = round(conf, 1)
    if conf < s["min_confidence"]:
        missing.append("confidence %.0f is below the %d needed" % (conf, s["min_confidence"]))
    if block:
        action = "NO TRADE"
    elif missing:
        action = "WATCH"
    else:
        action = "BUY"
    return {"symbol": a["symbol"], "name": a["name"], "class": a["class"], "action": action, "blockers": block, "missing": missing,
            "levels": lv, "confidence": conf, "confidence_components": comp, "hist_entry": hes, "regime": rtxt,
            "dip": row["dip"], "quality": row["quality"], "verdict": row["verdict"]}


def hist_entry(pool):
    if not pool:
        return {"score": 0.0, "n": 0, "median_pct": None}
    return {"score": round(100 * sum(1 for x in pool if x > 0) / len(pool), 1), "n": len(pool),
            "median_pct": round(statistics.median(pool), 2)}


def make_original(a, row, asm, res, s, cfg_hash, now_ts, created_bar, llm_model):
    lv = asm["levels"]
    pros = (res or {}).get("pros", [])[:3]
    cons = (res or {}).get("cons", [])[:3]
    links = [{"title": i["title"], "source": i["source"], "tier": i["tier"], "link": i["link"]}
             for i in ((res or {}).get("pros", []) + (res or {}).get("cons", []))[:6]]
    thesis = ("%s fell %.1f%% in 30 days (%s). Price-based quality is %.0f/100 and past similar setups were positive %.0f%% of the time "
              "(%d cases). Strategy: buy a quality dip on a pullback entry and aim for recovery toward the 52-week high."
              % (a["name"], abs(row["ret30"]), row["cause"].lower(), row["quality"], asm["hist_entry"]["score"], asm["hist_entry"]["n"]))
    return {"symbol": a["symbol"], "name": a["name"], "class": a["class"], "currency": row["currency"], "direction": "BUY",
            "created_bar": created_bar, **{k: lv[k] for k in ("ref_price", "entry_limit", "entry_zone", "stop", "t1", "t2", "atr",
                                                               "risk_pct", "pot_t1_pct", "pot_t2_pct", "rr_t1", "rr_t2", "position_pct",
                                                               "stop_type", "target_basis")},
            "price_check": row["price_check"], "expected_hold_days": "up to %d trading days" % s["max_hold_days"],
            "entry_expiry": "unfilled after %d trading days" % s["entry_window_days"],
            "confidence": asm["confidence"], "confidence_components": asm["confidence_components"],
            "confidence_note": "Weighted score of inputs, not a probability of profit.",
            "strategy": "dip-recovery", "strategy_version": s["strategy_version"], "engine": s["engine"], "llm_model": llm_model,
            "config_hash": cfg_hash, "thesis": thesis, "bull_case": [p["title"] for p in pros] or ["Quality score and trend are intact on price data"],
            "bear_case": [c["title"] for c in cons] or ["Dip may continue; cause not confirmed by news"],
            "risks": ["Stop may fill worse than its price (gaps, slippage)", "Price-based quality cannot see company fundamentals",
                      "Research keywords can misread headlines"],
            "invalidation": ["Close below the stop", "Verdict turns Avoid / falling knife", "Red-flag news (fraud, default, hack)",
                             "Held longer than %d trading days" % s["max_hold_days"]],
            "research_links": links, "hist_entry": asm["hist_entry"], "regime": asm["regime"], "dip": row["dip"],
            "quality": row["quality"], "verdict": row["verdict"], "cause": row["cause"],
            "params": {k: s[k] for k in ("slippage_pct", "round_trip_cost_pct", "t1_fraction", "trail_atr_mult", "max_hold_days",
                                         "entry_window_days")}}


def signal_id(sym, ts):
    safe = "".join(ch for ch in sym if ch.isalnum())
    return "DR-%s-%s-%s" % (ts[:10].replace("-", ""), safe, hashlib.sha1((sym + ts).encode()).hexdigest()[:6])


# ------------------------------------------------------------ monitoring
def E(t, sid, d):
    return {"type": t, "signal_id": sid, "data": d}


def monitor(sig, bars, today, fx=None):
    """Replays new COMPLETED bars against one open/pending signal; returns ledger events."""
    sid, o = sig["id"], sig["original"]
    P = o["params"]
    ev = []
    st = {"status": sig["status"], "stop": sig["stop"], "t1_hit": sig["t1_hit"], "remaining": sig["remaining"],
          "hi_close": sig["hi_close"], "bars_held": sig["bars_held"], "pending": sig["pending_bars"], "fill": sig["fill"]}
    fxf = fx or (lambda d: None)

    def close(price, reason, date, ambiguous=False):
        if st["remaining"] > 1e-9:
            ev.append(E("EXIT_LEG", sid, {"price": round(price, 4), "fraction": round(st["remaining"], 6), "reason": reason, "date": date}))
        ev.append(E("CLOSED", sid, {"reason": reason, "date": date, "ambiguous": ambiguous, "fx": fxf(date)}))
        st["status"], st["remaining"] = "CLOSED", 0.0

    for b in bars:
        if st["status"] == "CLOSED" or b["date"] >= today or b["date"] <= sig["last_bar"]:
            continue
        ev.append(E("PRICE_OBS", sid, {"date": b["date"], "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"]}))
        entry_bar = entry_gap = False
        if st["status"] == "PENDING":
            st["pending"] += 1
            lim = o["entry_limit"]
            gap = b["o"] <= lim
            if gap and b["o"] <= st["stop"]:
                ev.append(E("CLOSED", sid, {"reason": "CANCELLED_GAP_BELOW_STOP", "date": b["date"]}))
                st["status"] = "CLOSED"
                continue
            if gap:
                fill = b["o"]
            elif b["l"] <= lim:
                fill = lim
            else:
                if st["pending"] >= P["entry_window_days"]:
                    ev.append(E("CLOSED", sid, {"reason": "EXPIRED_NO_ENTRY", "date": b["date"]}))
                    st["status"] = "CLOSED"
                continue
            ev.append(E("ENTRY_TRIGGERED", sid, {"price": fill, "date": b["date"], "gap": gap, "bar_high": b["h"],
                                                 "bar_low": b["l"], "fx": fxf(b["date"])}))
            st.update(status="OPEN", fill=fill, remaining=1.0, bars_held=0)
            entry_bar, entry_gap = True, gap
        else:
            st["bars_held"] += 1
        stop = st["stop"]
        tgt = o["t1"] if not st["t1_hit"] else o["t2"]
        hit_stop = b["l"] <= stop
        hit_tgt = b["h"] >= tgt and (not entry_bar or entry_gap)
        if entry_bar and not entry_gap and b["h"] >= tgt:
            ev.append(E("NOTE", sid, {"ambiguous": True, "text": "Target level was touched on the entry bar; order of entry vs target "
                                                                  "cannot be known from daily data, so it was not credited."}))
        if hit_stop and hit_tgt:
            if b["o"] <= stop:
                close(b["o"], "TRAIL" if st["t1_hit"] else "STOP", b["date"])
            else:
                close(stop, "AMBIGUOUS_STOP_OR_TARGET", b["date"], ambiguous=True)
            continue
        if hit_stop:
            close(min(stop, b["o"]), "TRAIL" if st["t1_hit"] else "STOP", b["date"])
            continue
        if hit_tgt:
            if not st["t1_hit"]:
                f = P["t1_fraction"]
                ev.append(E("EXIT_LEG", sid, {"price": round(max(o["t1"], b["o"]), 4), "fraction": f, "reason": "T1", "date": b["date"]}))
                st["t1_hit"], st["remaining"], st["hi_close"] = True, round(st["remaining"] - f, 6), b["c"]
                if st["fill"] > stop:
                    ev.append(E("STOP_UPDATED", sid, {"stop": round(st["fill"], 4), "date": b["date"], "reason": "moved to break-even after T1"}))
                    st["stop"] = st["fill"]
                if b["h"] >= o["t2"]:
                    close(max(o["t2"], b["o"]), "T2", b["date"])
                    continue
            else:
                close(max(o["t2"], b["o"]), "T2", b["date"])
                continue
        if st["t1_hit"]:
            st["hi_close"] = max(st["hi_close"] or b["c"], b["c"])
            ns = max(st["stop"], st["hi_close"] - P["trail_atr_mult"] * o["atr"], st["fill"])
            if ns > st["stop"] + 1e-9:
                ev.append(E("STOP_UPDATED", sid, {"stop": round(ns, 4), "date": b["date"], "reason": "trailing"}))
                st["stop"] = ns
        if not entry_bar and st["bars_held"] >= P["max_hold_days"]:
            close(b["c"], "TIME_EXIT", b["date"])
    return ev


def invalidate(sig, row, res, s, last_close, last_date, fx=None):
    """Thesis invalidated: exit at the latest completed close (paper)."""
    why = None
    if row["verdict"] == "Avoid / falling knife":
        why = "verdict turned Avoid / falling knife"
    elif row["verdict"] == "Possible data error":
        why = "price data became unreliable"
    elif res and res["why"]["red_flags"]:
        why = "red-flag news: " + ", ".join(res["why"]["red_flags"])
    if not why:
        return []
    sid = sig["id"]
    fxf = fx or (lambda d: None)
    if sig["status"] == "PENDING":
        return [E("CLOSED", sid, {"reason": "CANCELLED_THESIS", "date": last_date, "note": why})]
    ev = [E("NOTE", sid, {"text": "Thesis invalidated: " + why})]
    if sig["remaining"] > 1e-9:
        ev.append(E("EXIT_LEG", sid, {"price": round(last_close, 4), "fraction": round(sig["remaining"], 6),
                                      "reason": "THESIS_INVALIDATED", "date": last_date}))
    ev.append(E("CLOSED", sid, {"reason": "THESIS_INVALIDATED", "date": last_date, "ambiguous": False, "fx": fxf(last_date)}))
    return ev


# ------------------------------------------------------------ review
def review(sig):
    o, P = sig["original"], sig["original"]["params"]
    entry = sig["fill"]
    risk = entry - o["stop"]
    mfe = (sig["max_high"] / entry - 1) * 100 if sig["max_high"] else None
    mae = (sig["min_low"] / entry - 1) * 100 if sig["min_low"] else None
    t1_dist = (o["t1"] / entry - 1) * 100
    reason = sig["close_reason"]
    won = (sig["net_return"] or 0) > 0
    stop_note = ("Stop was hit; the worst point reached was %.1f%% below entry against a planned risk of %.1f%%." % (abs(mae), o["risk_pct"])
                 if reason in ("STOP", "AMBIGUOUS_STOP_OR_TARGET") and mae is not None else
                 "Stop was not hit; the worst point was %.1f%% below entry (planned risk %.1f%%)." % (abs(mae or 0), o["risk_pct"]))
    if won and mae is not None and abs(mae) > 0.8 * o["risk_pct"]:
        stop_note += " The trade came close to the stop, so the stop was tight."
    if sig["t1_hit"]:
        tgt_note = "First target was reached: the recovery assumption held." + (" Second target also reached." if reason == "T2" else "")
    elif mfe is not None and mfe >= 0.7 * t1_dist:
        tgt_note = "First target was a near-miss (best %.1f%% vs %.1f%% needed): targets may be slightly optimistic." % (mfe, t1_dist)
    else:
        tgt_note = "First target was not reached (best %.1f%% vs %.1f%% needed): the recovery did not materialise." % (mfe or 0, t1_dist)
    return {"outcome": "win" if won else "loss", "net_return_pct": sig["net_return"], "close_reason": reason,
            "assumptions_correct": ["Recovery toward first target"] if sig["t1_hit"] else [],
            "assumptions_wrong": [] if sig["t1_hit"] else ["Recovery toward first target did not happen"],
            "stop_review": stop_note, "target_review": tgt_note,
            "regime_at_entry": o["regime"], "consistent_with_strategy": "Yes: all entry gates were recorded as passed at creation.",
            "mfe_pct": round(mfe, 2) if mfe is not None else None, "mae_pct": round(mae, 2) if mae is not None else None,
            "improvement_proposals": ["Proposal only (needs a new strategy version and independent testing before use): "
                                      "review whether the stop multiple or target basis fits this asset class."],
            "ambiguous": sig["ambiguous"]}


# ------------------------------------------------------------ metrics
def metrics(sigs, s, now=None):
    """Includes every losing, ambiguous, expired and cancelled signal. Nothing is excluded."""
    sigs = list(sigs)
    entered = [x for x in sigs if x["status"] == "CLOSED" and x["fill"] is not None and x["net_return"] is not None]
    never = [x for x in sigs if x["status"] == "CLOSED" and x["fill"] is None]
    opn = [x for x in sigs if x["status"] != "CLOSED"]
    wins = [x["net_return"] for x in entered if x["net_return"] > 0]
    loss = [x["net_return"] for x in entered if x["net_return"] <= 0]
    eq, peak, mdd = 1.0, 1.0, 0.0
    for x in sorted(entered, key=lambda z: z["closed_date"]):
        eq *= 1 + (x["net_return"] / 100) * (x["original"]["position_pct"] / 100)
        peak = max(peak, eq)
        mdd = min(mdd, eq / peak - 1)
    pf = (sum(wins) / abs(sum(loss))) if loss and sum(loss) != 0 else None
    hold = [(datetime.fromisoformat(x["closed_date"]) - datetime.fromisoformat(x["fill_date"])).days for x in entered]
    best = max(entered, key=lambda z: z["net_return"], default=None)
    worst = min(entered, key=lambda z: z["net_return"], default=None)
    f = lambda x: round(x, 2) if x is not None else None
    return {"total": len(sigs), "open": len(opn), "closed_trades": len(entered), "winners": len(wins), "losers": len(loss),
            "expired_or_cancelled": len(never), "ambiguous": sum(1 for x in entered if x["ambiguous"]),
            "win_rate_pct": f(100 * len(wins) / len(entered)) if entered else None,
            "avg_win_pct": f(statistics.mean(wins)) if wins else None, "avg_loss_pct": f(statistics.mean(loss)) if loss else None,
            "profit_factor": f(pf), "expectancy_pct": f(statistics.mean([x["net_return"] for x in entered])) if entered else None,
            "cumulative_net_return_pct": f((eq - 1) * 100) if entered else None, "max_drawdown_pct": f(mdd * 100) if entered else None,
            "avg_holding_days": f(statistics.mean(hold)) if hold else None,
            "best": {"id": best["id"], "symbol": best["original"]["symbol"], "net_return_pct": best["net_return"]} if best else None,
            "worst": {"id": worst["id"], "symbol": worst["original"]["symbol"], "net_return_pct": worst["net_return"]} if worst else None,
            "note": "Cumulative return compounds each trade at its risk-based position size. Win rate is not a probability of future profit."}


def group_metrics(sigs, s, now):
    def grp(keyf):
        g = {}
        for x in sigs:
            g.setdefault(str(keyf(x)), []).append(x)
        return {k: metrics(v, s) for k, v in sorted(g.items())}
    band = lambda x: "%d-%d" % (int(x["original"]["confidence"] // 10 * 10), int(x["original"]["confidence"] // 10 * 10 + 10))
    out = {"all": metrics(sigs, s), "by_class": grp(lambda x: x["original"]["class"]),
           "by_asset": grp(lambda x: x["original"]["symbol"]),
           "by_strategy": grp(lambda x: x["original"]["strategy"] + " " + x["original"]["strategy_version"]),
           "by_confidence": grp(band), "by_model": grp(lambda x: x["original"]["engine"]), "by_period": {}}
    for label, days in (("3m", 91), ("6m", 182), ("12m", 365)):
        cut = (now - timedelta(days=days)).date().isoformat()
        out["by_period"][label] = metrics([x for x in sigs if x["created_ts"][:10] >= cut], s)
    return out


def calibration(sigs):
    rows = []
    done = [x for x in sigs if x["status"] == "CLOSED" and x["fill"] is not None and x["net_return"] is not None]
    for lo in range(40, 100, 10):
        grp = [x for x in done if lo <= x["original"]["confidence"] < lo + 10]
        wr = round(100 * sum(1 for x in grp if x["net_return"] > 0) / len(grp), 1) if len(grp) >= 10 else None
        rows.append({"band": "%d-%d" % (lo, lo + 10), "n": len(grp), "win_rate_pct": wr,
                     "note": None if wr is not None else "fewer than 10 closed signals: not enough to judge"})
    return {"rows": rows, "note": "Confidence is only meaningful as a probability if higher bands show higher win rates over many signals."}


def benchmark_compare(sigs, hist, assets):
    """Per closed signal: same-window return of the asset (buy and hold) and of its benchmark."""
    def ret(sym, d0, d1):
        h = hist.get(sym)
        if not h or d0 not in h["dates"] or d1 not in h["dates"]:
            return None
        return (h["closes"][h["dates"].index(d1)] / h["closes"][h["dates"].index(d0)] - 1) * 100
    out = []
    for x in sigs:
        if x["status"] != "CLOSED" or x["fill"] is None or x["net_return"] is None:
            continue
        sym = x["original"]["symbol"]
        bench = next((a.get("bench") for a in assets if a["symbol"] == sym), None) or ("^NSEI" if sym.endswith(".NS") else "^GSPC")
        bh, bm = ret(sym, x["fill_date"], x["closed_date"]), ret(bench, x["fill_date"], x["closed_date"])
        x["bh_return"], x["bench_return"], x["bench"] = bh, bm, bench
        if bh is not None and bm is not None:
            out.append((x["net_return"], bh, bm))
    if not out:
        return {"n": 0, "note": "No closed signals yet."}
    m = lambda i: round(statistics.mean(o[i] for o in out), 2)
    return {"n": len(out), "signals_avg_pct": m(0), "buy_and_hold_avg_pct": m(1), "benchmark_avg_pct": m(2),
            "note": "Same entry-to-exit window. Buy-and-hold has no stops, costs or slippage."}


def reports(sigs, s, now):
    out = {}
    for label, days in (("weekly", 7), ("monthly", 30)):
        cut = (now - timedelta(days=days)).date().isoformat()
        created = [x for x in sigs if x["created_ts"][:10] >= cut]
        closed = [x for x in sigs if x["closed_date"] and x["closed_date"] >= cut]
        m = metrics(closed, s)
        out[label] = {"since": cut, "new_signals": len(created), "closed": len(closed), "wins": m["winners"], "losses": m["losers"],
                      "expectancy_pct": m["expectancy_pct"],
                      "lessons": [x["review"]["target_review"] for x in closed if x.get("review")][:3],
                      "note": "Proposed strategy changes need a new version number and independent testing; existing signals are never edited."}
    return out
