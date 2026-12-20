import json, math, os, random, tempfile, unittest
from datetime import datetime, timezone, timedelta
import ledger as L, research as R, signals as S, engine

CFG = json.load(open("config.json"))
SG = CFG["signals"]

def bar(d, o, h, l, c): return {"date": d, "o": o, "h": h, "l": l, "c": c}
def day(n): return (datetime(2026, 1, 1) + timedelta(days=n)).strftime("%Y-%m-%d")

def mk(ledger, entry=100.0, stop=90.0, t1=110.0, t2=120.0, atr=3.0, created="2026-01-01"):
    o = {"symbol": "X", "name": "X", "class": "Stock (US)", "currency": "USD", "direction": "BUY", "created_bar": created,
         "ref_price": 101, "entry_limit": entry, "entry_zone": [entry, 101], "stop": stop, "t1": t1, "t2": t2, "atr": atr,
         "risk_pct": 10, "pot_t1_pct": 10, "pot_t2_pct": 20, "rr_t1": 1, "rr_t2": 2, "position_pct": 10, "confidence": 70,
         "strategy": "dip-recovery", "strategy_version": "v", "engine": "rules-v1", "regime": "r",
         "params": {"slippage_pct": 0.1, "round_trip_cost_pct": 0.2, "t1_fraction": 0.5, "trail_atr_mult": 2.0,
                    "max_hold_days": 63, "entry_window_days": 5}}
    ledger.append([{"type": "SIGNAL_CREATED", "signal_id": "S1", "data": o}], "2026-01-01T00:00:00")
    return o

def run(bars, today="2027-01-01", **kw):
    lg = L.Ledger(os.path.join(tempfile.mkdtemp(), "l.jsonl")); mk(lg, **kw)
    sigs, _ = L.replay(lg.events)
    lg.append(S.monitor(sigs["S1"], bars, today), "t")
    sigs, _ = L.replay(lg.events)
    return sigs["S1"], lg

class Ledger(unittest.TestCase):
    def test_chain_and_tamper(self):
        p = os.path.join(tempfile.mkdtemp(), "l.jsonl"); lg = L.Ledger(p); mk(lg); lg.save()
        lg2 = L.Ledger(p); self.assertTrue(lg2.verify()[0])
        lines = open(p).read().replace('"stop":90.0', '"stop":50.0'); open(p, "w").write(lines)
        self.assertFalse(L.Ledger(p).verify()[0])
    def test_append_only_file(self):
        p = os.path.join(tempfile.mkdtemp(), "l.jsonl"); lg = L.Ledger(p); mk(lg); lg.save()
        first = open(p).read(); lg.append([{"type": "NOTE", "signal_id": "S1", "data": {"text": "x"}}], "t"); lg.save()
        self.assertTrue(open(p).read().startswith(first))

class Monitor(unittest.TestCase):
    def test_stop_hit_and_original_frozen(self):
        s, lg = run([bar(day(1), 101, 102, 99, 100), bar(day(2), 99, 99, 85, 86)])
        self.assertEqual(s["close_reason"], "STOP"); self.assertLess(s["net_return"], -9)
        self.assertEqual(s["original"]["stop"], 90.0)
    def test_not_filled_expires_not_a_trade(self):
        s, _ = run([bar(day(i), 105, 106, 103, 104) for i in range(1, 6)])
        self.assertEqual(s["close_reason"], "EXPIRED_NO_ENTRY"); self.assertIsNone(s["fill"]); self.assertIsNone(s["net_return"])
    def test_t1_then_trail_up_never_down(self):
        bars = [bar(day(1), 101, 102, 99, 100), bar(day(2), 100, 111, 100, 110), bar(day(3), 110, 118, 109, 117),
                bar(day(4), 117, 118, 112, 113)]
        s, lg = run(bars)
        self.assertTrue(s["t1_hit"]); self.assertGreaterEqual(s["stop"], 100)
        self.assertEqual(s["original"]["stop"], 90.0)
        self.assertEqual(s["status"], "CLOSED" if s["close_reason"] else "OPEN")
    def test_t1_and_t2_same_bar(self):
        s, _ = run([bar(day(1), 101, 102, 99, 100), bar(day(2), 100, 125, 100, 124)])
        self.assertEqual(s["close_reason"], "T2"); self.assertGreater(s["net_return"], 14)
    def test_same_bar_conflict_is_ambiguous_worst_case(self):
        s, _ = run([bar(day(1), 101, 102, 99, 100), bar(day(2), 100, 112, 88, 100)])
        self.assertTrue(s["ambiguous"]); self.assertEqual(s["close_reason"], "AMBIGUOUS_STOP_OR_TARGET"); self.assertLess(s["net_return"], 0)
    def test_entry_bar_target_not_credited(self):
        s, _ = run([bar(day(1), 104, 111, 99, 108)])
        self.assertTrue(s["ambiguous"]); self.assertFalse(s["t1_hit"])
    def test_gap_down_through_stop_exits_at_open(self):
        s, _ = run([bar(day(1), 101, 102, 99, 100), bar(day(2), 85, 86, 84, 85)])
        self.assertEqual(s["exits"][-1]["price"], 85)
    def test_incomplete_today_bar_ignored(self):
        s, _ = run([bar(day(1), 101, 102, 99, 100), bar(day(2), 99, 99, 85, 86)], today=day(2))
        self.assertEqual(s["status"], "OPEN")
    def test_time_exit(self):
        bars = [bar(day(1), 101, 102, 99, 100)] + [bar(day(i), 100, 102, 98, 100) for i in range(2, 70)]
        s, _ = run(bars); self.assertEqual(s["close_reason"], "TIME_EXIT")
    def test_no_reprocessing(self):
        s, lg = run([bar(day(1), 101, 102, 99, 100)])
        n = len(lg.events); lg.append(S.monitor(s, [bar(day(1), 101, 102, 99, 100)], "2027-01-01"), "t")
        self.assertEqual(n, len(lg.events))
    def test_amendment_keeps_original(self):
        lg = L.Ledger(os.path.join(tempfile.mkdtemp(), "l.jsonl")); mk(lg)
        lg.append([{"type": "AMENDMENT", "signal_id": "S1", "data": {"field": "stop", "old": 90, "new": 95, "reason": "manual"}}], "t")
        s, _ = L.replay(lg.events); s = s["S1"]
        self.assertEqual(s["stop"], 95); self.assertEqual(s["original"]["stop"], 90); self.assertEqual(len(s["amendments"]), 1)
    def test_invalidation(self):
        s, lg = run([bar(day(1), 101, 102, 99, 100)])
        row = {"verdict": "Avoid / falling knife"}
        ev = S.invalidate(s, row, None, SG, 95.0, day(3)); lg.append(ev, "t")
        s2, _ = L.replay(lg.events); self.assertEqual(s2["S1"]["close_reason"], "THESIS_INVALIDATED")
        self.assertEqual(S.invalidate(s, {"verdict": "Strong candidate"}, None, SG, 95.0, day(3)), [])
    def test_inr_return(self):
        lg = L.Ledger(os.path.join(tempfile.mkdtemp(), "l.jsonl")); mk(lg)
        sigs, _ = L.replay(lg.events)
        lg.append(S.monitor(sigs["S1"], [bar(day(1), 101, 102, 99, 100), bar(day(2), 99, 99, 85, 86)], "2027-01-01",
                            fx=lambda d: 80.0 if d == day(1) else 88.0), "t")
        s, _ = L.replay(lg.events)
        self.assertLess(s["S1"]["net_return"], 0); self.assertGreater(s["S1"]["net_return_inr"], s["S1"]["net_return"])

class Metrics(unittest.TestCase):
    def sig(self, net, d0, d1, conf=70, st="CLOSED"):
        return {"id": "i%s" % net, "status": st, "fill": 100.0 if st == "CLOSED" else None, "net_return": net, "ambiguous": False,
                "closed_date": d1, "fill_date": d0, "created_ts": d0 + "T00:00:00",
                "original": {"symbol": "A", "class": "Index", "position_pct": 10, "confidence": conf, "strategy": "s", "strategy_version": "1",
                             "engine": "rules-v1"}}
    def test_metrics_include_losers(self):
        m = S.metrics([self.sig(10, "2026-01-01", "2026-02-01"), self.sig(-5, "2026-02-01", "2026-03-01"),
                       self.sig(-5, "2026-03-01", "2026-04-01"), self.sig(None, "2026-03-01", "2026-03-08", st="OPEN")], SG)
        self.assertEqual((m["winners"], m["losers"], m["open"]), (1, 2, 1)); self.assertEqual(m["profit_factor"], 1.0)
        self.assertAlmostEqual(m["expectancy_pct"], 0.0); self.assertLess(m["max_drawdown_pct"], 0)
    def test_calibration_hides_small_samples(self):
        c = S.calibration([self.sig(5, "2026-01-01", "2026-02-01")])
        self.assertTrue(all(r["win_rate_pct"] is None for r in c["rows"]))

class Levels(unittest.TestCase):
    def hist(self, n=300, seed=3):
        random.seed(seed); c = [100.0]
        for _ in range(n - 1): c.append(c[-1] * math.exp(random.gauss(0.0003, 0.01)))
        c = c[:-40] + [c[-41] * (1 - 0.004 * i) for i in range(1, 41)]
        return {"closes": c, "highs": [x * 1.005 for x in c], "lows": [x * 0.995 for x in c], "opens": c, "dates": [day(i) for i in range(n)]}
    def test_levels_sane(self):
        lv, rej = S.build_levels(self.hist(), SG)
        if lv:
            self.assertLess(lv["stop"], lv["entry_limit"]); self.assertLess(lv["entry_limit"], lv["t1"]); self.assertLessEqual(lv["t1"], lv["t2"])
            self.assertGreaterEqual(lv["rr_t1"], SG["min_rr_t1"])
        else: self.assertTrue(rej)
    def test_wide_stop_rejected(self):
        s = dict(SG, max_risk_pct=0.1); self.assertIsNotNone(S.build_levels(self.hist(), s)[1])
    def test_stabilising(self):
        self.assertTrue(S.stabilising([5, 4, 3, 2, 1, 1, 1, 2, 3, 3, 3.1, 3.2]))
        self.assertFalse(S.stabilising([5, 4, 3, 2.5, 2.4, 2.3, 2.2, 2.1, 2.0, 1.9, 1.8, 1.7]))
    def test_assess_blocks_red_flag_and_requires_research(self):
        h = self.hist(); row = {"symbol": "X", "dip": 80, "quality": 80, "verdict": "Strong candidate", "ret30": -20, "cause": "Market-wide",
                                "price_check": {"status": "ok"}, "currency": "USD"}
        a = {"symbol": "X", "name": "X", "class": "Stock (US)"}; hes = {"score": 70, "n": 50, "median_pct": 3}
        res_flag = {"available": True, "pros": [], "cons": [], "why": {"red_flags": ["fraud"]}}
        self.assertEqual(S.assess(a, row, h, res_flag, hes, SG, {})["action"], "NO TRADE")
        r = S.assess(a, row, h, None, hes, SG, {})
        self.assertNotEqual(r["action"], "BUY"); self.assertLessEqual(r["confidence"], 70)

class Research(unittest.TestCase):
    RSS = """<rss><channel><item><title>Acme profit falls as guidance cut - Reuters</title><link>https://news.google.com/x1</link>
    <pubDate>%s</pubDate><source url="https://www.reuters.com">Reuters</source></item>
    <item><title>Acme gets analyst upgrade, buy rating - Some Blog</title><link>https://news.google.com/x2</link><pubDate>%s</pubDate>
    <source url="https://someblog.example">Some Blog</source></item>
    <item><title>Acme faces fraud probe by SEBI - Mint</title><link>https://news.google.com/x3</link><pubDate>%s</pubDate>
    <source url="https://www.livemint.com">Mint</source></item></channel></rss>"""
    def items(self):
        from email.utils import format_datetime
        now = format_datetime(datetime.now(timezone.utc))
        return R.parse_rss(self.RSS % (now, now, now), "news")
    def test_parse_and_tier(self):
        it = self.items(); self.assertEqual(it[0]["title"], "Acme profit falls as guidance cut"); self.assertEqual(it[0]["domain"], "reuters.com")
        p = R.prepare(it, CFG); tiers = {i["domain"]: i["tier"] for i in p}
        self.assertEqual(tiers["reuters.com"], "Top-rated outlet"); self.assertEqual(tiers["someblog.example"], "Unrated")
    def test_stance_themes_flags(self):
        self.assertEqual(R.stance("analyst upgrade buy rating"), 1); self.assertEqual(R.stance("profit falls, guidance cut"), -1)
        self.assertIn("Earnings / guidance", R.themes_of("Profit falls as guidance cut")); self.assertTrue(R.red_flags_of("fraud probe"))
    def test_analyse_has_why_pros_cons_and_redflag(self):
        a = {"symbol": "ACME", "name": "Acme", "class": "Stock (US)"}
        row = {"ret30": -18.0, "cause": "Asset-specific (higher risk)", "verdict": "Watch"}
        res = R.analyse(a, row, self.items(), {"google_news": "ok"}, CFG)
        self.assertTrue(res["available"]); self.assertIn("down 18.0%", res["why"]["headline"])
        self.assertTrue(res["pros"]); self.assertTrue(res["cons"]); self.assertIn("fraud", res["why"]["red_flags"])
        self.assertTrue(all(x["link"] for x in res["pros"] + res["cons"]))
    def test_stocktwits_and_spam_flag(self):
        js = json.dumps({"messages": [{"id": i, "body": "to the moon buy now", "created_at": "2026-12-15T10:00:00Z",
                                       "user": {"username": "bot1"}, "entities": {"sentiment": {"basic": "Bullish"}}} for i in range(8)]})
        it = R.prepare(R.parse_stocktwits(js), CFG, now=datetime(2026, 12, 16, tzinfo=timezone.utc))
        sm = R.social_summary(it, "Watch"); self.assertEqual(sm["bullish_pct"], 100); self.assertTrue(sm["flags"])
    def test_x_off_without_token_and_failures_reported(self):
        R.http_get = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("blocked"))
        R.time.sleep = lambda s: None
        items, st = R.collect({"symbol": "AAPL", "name": "Apple", "class": "Stock (US)"}, CFG, env={})
        self.assertIn("error", st["google_news"]); self.assertIn("off", st["x"]); self.assertEqual(items, [])
    def test_llm_json_parse(self):
        d = R.parse_llm_json('Here: {"why":"Because [1]","pros":["a"],"cons":["b"],"open_questions":[]}')
        self.assertEqual(d["pros"], ["a"])

class Breaker(unittest.TestCase):
    def test_channel_skipped_after_three_failures(self):
        R.CHAN_FAILS.clear(); R.time.sleep = lambda s: None
        R.http_get = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("blocked"))
        a = {"symbol": "AAPL", "name": "Apple", "class": "Stock (US)"}
        for _ in range(4): items, st = R.collect(a, CFG, env={})
        self.assertIn("skipped", st["reddit"]); self.assertIn("skipped", st["google_news"]); R.CHAN_FAILS.clear()

class Pipeline(unittest.TestCase):
    def test_engine_end_to_end_fake(self):
        random.seed(5)
        def mkh(drop):
            c = [100.0]
            for _ in range(900): c.append(c[-1] * math.exp(random.gauss(0.0006, 0.009)))
            if drop: c = c[:-30] + [c[-31] * (1 - 0.006 * i) for i in range(1, 31)] + [c[-31] * 0.84 * 1.02]
            return {"dates": [day(i) for i in range(len(c))], "closes": c, "highs": [x * 1.004 for x in c], "lows": [x * 0.996 for x in c],
                    "opens": c, "vols": [1e9] * len(c), "currency": "USD", "live": c[-1]}
        hist = {"A": mkh(True), "^GSPC": mkh(False), "INR=X": mkh(False)}
        cfg = json.loads(json.dumps(CFG)); cfg["assets"] = [{"symbol": "A", "name": "A", "class": "Stock (US)", "bench": "^GSPC"}]
        row = {"symbol": "A", "name": "A", "class": "Stock (US)", "currency": "USD", "dip": 75, "quality": 75, "verdict": "Strong candidate",
               "ret30": -16.0, "cause": "Market-wide", "price_check": {"status": "ok"}}
        res = {"A": {"available": True, "pros": [{"title": "upgrade", "source": "s", "tier": "Unrated", "link": "l"}], "cons": [],
                     "why": {"red_flags": [], "headline": "h"}, "items": []}}
        cfg["signals"]["min_hist_samples"] = 1; cfg["signals"]["min_hist_entry_score"] = 0
        now = datetime(2027, 6, 1, tzinfo=timezone.utc); lp = os.path.join(tempfile.mkdtemp(), "l.jsonl"); errs = []
        out = engine.signals_stage(cfg, hist, [row], res, [5.0] * 20, now, errs, ledger_path=lp)
        self.assertNotIn("error", out); self.assertTrue(out["ledger"]["verified"])
        self.assertIn(out["assessments"][0]["action"], ("BUY", "WATCH", "NO TRADE"))
        n1 = len(L.Ledger(lp).events)
        out2 = engine.signals_stage(cfg, hist, [row], res, [5.0] * 20, now, errs, ledger_path=lp)   # same run again: no duplicate signal
        self.assertEqual(len([s for s in out2["signals"]]), len(out["signals"]))
        self.assertTrue(L.Ledger(lp).verify()[0])
if __name__ == "__main__": unittest.main()
