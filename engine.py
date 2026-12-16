"""Glue: research stage and signal stage, called from scan.py."""
import bisect, json, os
from datetime import datetime, timezone

import ledger as L
import research as R
import signals as S

HERE = os.path.dirname(os.path.abspath(__file__))


def research_stage(cfg, rows, assets, open_syms, errors):
    rc = cfg["research"]
    out = {}
    if not rc["enabled"]:
        return out
    by_sym = {r["symbol"]: r for r in rows}
    amap = {a["symbol"]: a for a in assets}
    cands = sorted([r for r in rows if r["verdict"] != "No dip"], key=lambda r: -r["dip"])
    syms = [r["symbol"] for r in cands[: rc["max_assets"]]]
    syms += [x for x in open_syms if x in by_sym and x not in syms]
    key = os.environ.get("ANTHROPIC_API_KEY")
    for sym in syms:
        a, row = amap[sym], by_sym[sym]
        try:
            items, status = R.collect(a, cfg)
            res = R.analyse(a, row, items, status, cfg)
            if rc.get("llm_enabled") and key and res["items"]:
                try:
                    res["ai_summary"] = R.llm_summary(a, row, res, cfg, key)
                    res["ai_summary"]["label"] = "AI summary of headlines (%s). Unverified." % rc["llm_model"]
                except Exception as e:
                    res["ai_summary_error"] = str(e)[:100]
            out[sym] = res
            row["why"] = res["why"]["headline"]
        except Exception as e:
            errors.append("research %s: %s" % (sym, e))
    return out


def fx_func(hist, row_currency, asset_class):
    h = hist.get("INR=X")
    if not h or row_currency != "USD" or asset_class in ("Index", "Currency"):
        return None

    def f(date):
        i = bisect.bisect_right(h["dates"], date) - 1
        return h["closes"][i] if i >= 0 else None
    return f


def signals_stage(cfg, hist, rows, res_out, pool, now, errors, ledger_path=None):
    s = cfg["signals"]
    today = now.date().isoformat()
    ts = now.isoformat(timespec="seconds")
    lg = L.Ledger(ledger_path or os.path.join(HERE, "docs", "ledger.jsonl"))
    ok, bad = lg.verify()
    if not ok:
        errors.append("LEDGER FAILED VERIFICATION at event %s: no new events were written" % bad)
        return {"error": "Ledger failed verification at event %s. Nothing was changed." % bad, "ledger": {"verified": False}}
    cfgh = S.config_hash(s)
    by_sym = {r["symbol"]: r for r in rows}
    amap = {a["symbol"]: a for a in cfg["assets"]}
    llm_model = cfg["research"]["llm_model"] if cfg["research"].get("llm_enabled") and os.environ.get("ANTHROPIC_API_KEY") else None

    # 1) monitor open/pending signals with new completed bars
    sigs, _ = L.replay(lg.events)
    data_gap = {}
    for sid, sig in sigs.items():
        if sig["status"] == "CLOSED":
            continue
        sym = sig["original"]["symbol"]
        h = hist.get(sym)
        if not h:
            data_gap[sid] = "no price data this run"
            continue
        fx = fx_func(hist, sig["original"]["currency"], sig["original"]["class"])
        lg.append(S.monitor(sig, S.bars_of(h), today, fx), ts)

    # 2) thesis invalidation
    sigs, _ = L.replay(lg.events)
    for sid, sig in sigs.items():
        if sig["status"] == "CLOSED":
            continue
        sym = sig["original"]["symbol"]
        row, h = by_sym.get(sym), hist.get(sym)
        if not row or not h:
            continue
        hc = S.completed(h, today)
        fx = fx_func(hist, sig["original"]["currency"], sig["original"]["class"])
        lg.append(S.invalidate(sig, row, res_out.get(sym), s, hc["closes"][-1], hc["dates"][-1], fx), ts)

    # 3) new assessments and signals
    sigs, past = L.replay(lg.events)
    hes = S.hist_entry(pool)
    assessments, cands = [], []
    for row in rows:
        if row["dip"] < cfg["thresholds"]["dip_flag"] or row["symbol"] not in hist or row["class"] == "Currency":
            continue
        a = amap[row["symbol"]]
        hc = S.completed(hist[row["symbol"]], today)
        if len(hc["closes"]) < 60:
            continue
        asm = S.assess(a, row, hc, res_out.get(row["symbol"]), hes, s, hist)
        sym = row["symbol"]
        live = [x for x in sigs.values() if x["original"]["symbol"] == sym and x["status"] != "CLOSED"]
        recent = [x for x in sigs.values() if x["original"]["symbol"] == sym and x["closed_date"] and
                  (now.date() - datetime.fromisoformat(x["closed_date"]).date()).days < s["cooldown_days"]]
        if asm["action"] == "BUY" and live:
            asm["action"], asm["missing"] = "WATCH", ["a signal for this asset is already open (no duplicates)"]
        elif asm["action"] == "BUY" and recent:
            asm["action"], asm["missing"] = "WATCH", ["cooldown: a signal on this asset closed in the last %d days" % s["cooldown_days"]]
        assessments.append((asm, row, a, hc))
        if asm["action"] == "BUY":
            cands.append((asm, row, a, hc))
    cands.sort(key=lambda t: -t[0]["confidence"])
    created = set()
    for asm, row, a, hc in cands[: s["max_new_signals_per_run"]]:
        sid = S.signal_id(a["symbol"], ts)
        data = S.make_original(a, row, asm, res_out.get(a["symbol"]), s, cfgh, ts, hc["dates"][-1], llm_model)
        lg.append([{"type": "SIGNAL_CREATED", "signal_id": sid, "data": data}], ts)
        created.add(a["symbol"])
    for asm, row, a, hc in cands[s["max_new_signals_per_run"]:]:
        asm["action"], asm["missing"] = "WATCH", ["daily cap on new signals reached (a weak signal is worse than none)"]
    cut = lambda d: (now.date() - datetime.fromisoformat(d[:10]).date()).days
    for asm, row, a, hc in assessments:
        if asm["symbol"] in created:
            continue
        key = (asm["symbol"], asm["action"], tuple(asm["blockers"] + asm["missing"]))
        dup = any((p["symbol"], p["action"], tuple(p.get("reasons", []))) == key and cut(p["ts"]) < s["assessment_log_days"] for p in past)
        if not dup:
            lg.append([{"type": "ASSESSMENT", "signal_id": None, "data": {
                "symbol": asm["symbol"], "action": asm["action"], "reasons": list(key[2]), "confidence": asm["confidence"],
                "dip": asm["dip"], "quality": asm["quality"], "strategy_version": s["strategy_version"], "config_hash": cfgh}}], ts)

    # 4) post-trade reviews for newly closed trades
    sigs, _ = L.replay(lg.events)
    for sid, sig in sigs.items():
        if sig["status"] == "CLOSED" and sig["fill"] is not None and sig["net_return"] is not None and not sig["review"]:
            lg.append([{"type": "REVIEW", "signal_id": sid, "data": S.review(sig)}], ts)

    lg.save()
    sigs, _ = L.replay(lg.events)
    allsigs = list(sigs.values())
    bench = S.benchmark_compare(allsigs, hist, cfg["assets"])
    views = []
    for x in allsigs:
        h = hist.get(x["original"]["symbol"])
        last = h["closes"][-1] if h else None
        v = {k: x[k] for k in ("id", "status", "stop", "t1", "t2", "t1_hit", "fill", "fill_date", "exits", "closed_date", "close_reason",
                                "net_return", "net_return_inr", "ambiguous", "review", "amendments", "notes", "last_bar", "created_ts",
                                "max_high", "min_low", "bars_held")}
        v["original"] = x["original"]
        v["obs"] = x["obs"][-30:]
        v["last_price"] = last
        v["last_price_date"] = h["dates"][-1] if h else None
        if x["status"] != "CLOSED" and last:
            v["unrealised_pct"] = round((last / x["fill"] - 1) * 100, 2) if x["fill"] else None
            v["live_status"] = ("Entry order waiting (limit %.4g)" % x["original"]["entry_limit"]) if x["status"] == "PENDING" else "Open"
            v["data_gap"] = data_gap.get(x["id"])
            if x["last_bar"] and (now.date() - datetime.fromisoformat(x["last_bar"]).date()).days > 5:
                v["data_gap"] = v["data_gap"] or "no completed price bars for more than 5 days"
        for k in ("bh_return", "bench_return", "bench"):
            if k in x:
                v[k] = x[k]
        views.append(v)
    views.sort(key=lambda v: v["created_ts"], reverse=True)
    active = sorted([v for v in views if v["status"] != "CLOSED"], key=lambda v: -v["original"]["confidence"])
    compact = [{"id": v["id"], "name": v["original"]["name"], "class": v["original"]["class"], "status": v["status"],
                "entry": v["original"]["entry_limit"], "stop": v["stop"], "t1": v["t1"], "t2": v["t2"],
                "confidence": v["original"]["confidence"], "rr": v["original"]["rr_t1"], "last_price": v["last_price"],
                "price_date": v["last_price_date"], "currency": v["original"]["currency"], "data_gap": v.get("data_gap")}
               for v in active[:5]]
    ok2, _ = lg.verify()
    out_assess = [{"symbol": a["symbol"], "name": a["name"], "class": a["class"], "action": a["action"], "confidence": a["confidence"],
                   "confidence_components": a["confidence_components"], "blockers": a["blockers"], "missing": a["missing"],
                   "levels": a["levels"], "hist_entry": a["hist_entry"], "regime": a["regime"], "dip": a["dip"],
                   "quality": a["quality"], "verdict": a["verdict"],
                   "created_signal": a["symbol"] in created} for a, _, _, _ in assessments]
    out_assess.sort(key=lambda z: ({"BUY": 0, "WATCH": 1, "NO TRADE": 2}[z["action"]], -z["confidence"]))
    return {"generated_at": ts, "strategy_version": s["strategy_version"], "engine": s["engine"], "config_hash": cfgh,
            "ledger": {"events": len(lg.events), "head": lg.head(), "verified": ok2,
                       "note": "Append-only, hash-chained. Tamper-evident, not tamper-proof."},
            "assessments": out_assess, "active": compact, "signals": views, "metrics": S.group_metrics(allsigs, s, now),
            "benchmark": bench, "calibration": S.calibration(allsigs), "reports": S.reports(allsigs, s, now),
            "notes": ["Paper trading only. Signals are research outputs, not guaranteed recommendations or advice.",
                      "Engine is a documented rule set (%s). Confidence is not a probability of profit." % s["engine"],
                      "Daily bars only: same-bar stop/target conflicts are marked ambiguous and counted at the stop.",
                      "Not modelled: fundamentals, investor-strategy research, historical crash analogues beyond this asset universe."]}
