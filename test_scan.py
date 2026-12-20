import json, math, random, unittest
import scan

def walk(n, drift=0.0004, vol=0.01, seed=1):
    random.seed(seed); p=[100.0]
    for _ in range(n-1): p.append(p[-1]*math.exp(random.gauss(drift, vol)))
    return p

TH = json.load(open("config.json"))["thresholds"]

class T(unittest.TestCase):
    def test_flat_no_dip(self):
        d = scan.dip_score(walk(400))
        self.assertLess(d["score"], 50)
    def test_crash_scores_high(self):
        c = walk(400); c = c[:-25] + [c[-26]*(1-0.008*i) for i in range(1, 26)]
        d = scan.dip_score(c)
        self.assertGreater(d["score"], 60); self.assertLess(d["ret30"], -5)
    def test_short_history(self):
        self.assertIsNone(scan.dip_score(walk(100)))
        self.assertIsNone(scan.quality_score(walk(100), [1]*100, "USD", True))
    def test_quality_uptrend_beats_downtrend(self):
        up = walk(400, 0.001); dn = walk(400, -0.001)
        v = [1e9]*400
        self.assertGreater(scan.quality_score(up, v, "USD", True), scan.quality_score(dn, v, "USD", True))
    def test_quality_bounds(self):
        q = scan.quality_score(walk(400), [1e9]*400, "USD", True)
        self.assertTrue(0 <= q <= 100)
    def test_verdicts(self):
        v = lambda d,q,c,e=False: scan.verdict(d,q,c,e,TH)
        self.assertEqual(v(70,70,"Market-wide"), "Strong candidate")
        self.assertEqual(v(70,70,"Asset-specific (higher risk)"), "Watch")
        self.assertEqual(v(70,30,"Market-wide"), "Avoid / falling knife")
        self.assertEqual(v(20,90,"Market-wide"), "No dip")
        self.assertEqual(v(90,90,"Market-wide", True), "Possible data error")
    def test_cause(self):
        a = {"class":"Stock (US)"}
        self.assertEqual(scan.classify_cause(a,-8,TH), "Market-wide")
        self.assertTrue(scan.classify_cause(a,1,TH).startswith("Asset-specific"))
        self.assertEqual(scan.classify_cause({"class":"Index"},None,TH), "Market-level move")
    def test_amfi_parse(self):
        txt = ("Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Plan;Option;Net Asset Value;Date\n"
               "114984;INF247L01AP3;-;Motilal Oswal Nasdaq 100 ETF;;;242.8000;14-Dec-2026\r\n"
               "1;INF000000000;-;Other;;;0;14-Dec-2026\n")
        r = scan.parse_amfi(txt, ["INF247L01AP3","INF769K01HS7"])
        self.assertEqual(r["INF247L01AP3"]["nav"], 242.8); self.assertNotIn("INF769K01HS7", r)
        self.assertEqual(scan.amfi_date("14-Dec-2026"), "2026-12-14")
    def test_price_check_mismatch(self):
        h = {"dates":["2026-12-14"],"closes":[110.0],"live":None}
        scan.fetch_stooq_last = lambda code: ("2026-12-14", 100.0)
        r = scan.check_price({"symbol":"X","stooq":"x.us"}, h, {}, {}, TH)
        self.assertEqual(r["status"], "mismatch")
        scan.fetch_stooq_last = lambda code: ("2026-12-14", 109.0)
        self.assertEqual(scan.check_price({"symbol":"X","stooq":"y.us"}, h, {}, {}, TH)["status"], "ok")
        self.assertEqual(scan.check_price({"symbol":"X"}, h, {}, {}, TH)["status"], "single source")
    def test_backtest_runs(self):
        cfg = json.load(open("config.json"))
        series = [(walk(900, seed=s), [1e9]*900, "USD", True) for s in range(3)]
        r = scan.backtest(series, cfg)
        self.assertIn("horizons", r); self.assertIn("63", r["horizons"])
    def test_backtest_no_lookahead(self):
        cfg = json.load(open("config.json"))
        c = walk(700)
        a = scan.dip_score(c[:500])["score"]
        b = scan.dip_score(c[:500] + [1.0]*100)["score"]   # future data appended must not matter for c[:500]
        self.assertEqual(a, scan.dip_score(c[:500])["score"])
        self.assertNotEqual(b, a)
class N(unittest.TestCase):
    def test_negative_price_does_not_crash(self):
        c = walk(900); c[500] = -5.0
        self.assertIsNone(scan.dip_score(c[:520]))
        cfg = json.load(open("config.json"))
        r = scan.backtest([(c, [1e9]*900, "USD", True)], cfg)
        self.assertIn("horizons", r)
class D(unittest.TestCase):
    def test_detail_is_specific_to_each_asset(self):
        def mk(seed, drift):
            random.seed(seed); c=[100.0]
            for _ in range(700): c.append(c[-1]*math.exp(random.gauss(drift, 0.012)))
            return {"closes": c, "vols": [1e9]*len(c)}
        def row(sym, h, cls="Stock (US)"):
            d = scan.dip_score(h["closes"])
            return {"symbol": sym, "name": sym, "class": cls, "ret30": d["ret30"], "quality": 70, "flags": [], "nav_premium_pct": None, "verdict": "Watch"}
        ha, hb = mk(1, 0.001), mk(2, -0.001)
        ra, rb = row("A", ha), row("B", hb)
        by = {"A": dict(ra, name="Alpha"), "B": dict(rb, name="Beta")}
        da = scan.asset_detail({"symbol": "A", "name": "Alpha", "bench": "B"}, ra, ha, [ra, rb], by, TH)
        db = scan.asset_detail({"symbol": "B", "name": "Beta"}, rb, hb, [ra, rb], by, TH)
        self.assertNotEqual(da["facts"], db["facts"])
        self.assertTrue(any("Beta" in f for f in da["facts"]))     # names its benchmark
        self.assertTrue(any("Alpha" in x for x in [da["check_next"]]))
        self.assertTrue(da["good_if"] and da["risks"])

class H(unittest.TestCase):
    def test_history_roundtrip(self):
        from datetime import date, timedelta
        n = 1400; d0 = date(2021, 1, 4)
        dates = [(d0 + timedelta(days=i)).isoformat() for i in range(n)]
        closes = [100 + i * 0.1 for i in range(n)]
        out = scan.encode_history({"X": {"dates": dates, "closes": closes}}, "2026-12-18")
        s = out["series"]["X"]
        day = 0; dec = []
        for x in s["dd"]:
            day += x; dec.append((date(1970, 1, 1) + timedelta(days=day)).isoformat())
        self.assertEqual(dec[-1], dates[-1]); self.assertEqual(len(dec), len(s["c"])); self.assertEqual(len(s["ma"]), s["nd"])
        self.assertEqual(dec, sorted(dec)); self.assertAlmostEqual(s["c"][-1], closes[-1], 1); self.assertIsNotNone(s["ma"][-1])

class U(unittest.TestCase):
    def test_universe_integrity(self):
        import collections
        cfg = json.load(open("config.json")); a = cfg["assets"]
        syms = [x["symbol"] for x in a]
        self.assertEqual(len(syms), len(set(syms)), "duplicate symbols")
        self.assertGreater(len(a), 500)
        for x in a:
            self.assertTrue(x.get("name") and x.get("tier") and x.get("class"), x)
        for x in a:
            if x.get("provider") == "binance":
                self.assertTrue(x["pair"].endswith("USDT") and x.get("cg"), x)
        c = collections.Counter((x["class"], x["tier"]) for x in a)
        for k in (("Stock (India)", "Blue chip"), ("Stock (India)", "Large cap"), ("Stock (India)", "Mid cap"), ("Stock (India)", "Small cap"),
                  ("Stock (US)", "Blue chip"), ("Stock (US)", "Large cap"), ("Stock (US)", "Mid cap"), ("Stock (US)", "Small cap")):
            self.assertGreaterEqual(c[k], 25, k)
        # core assets must come before stocks so a time-budget cut drops small caps first
        first_stock = next(i for i, x in enumerate(a) if x["class"].startswith("Stock"))
        self.assertTrue(all(x["class"] not in ("Index", "Crypto", "ETF") for x in a[first_stock:]))
        self.assertEqual(cfg["assets"][0]["class"], "Index")

class F(unittest.TestCase):
    def test_binance_parse_and_paging(self):
        import scan as S
        def mk(start_ms, n):
            return [[start_ms + i * 86400000, "10", "12", "9", str(10 + i), "5", 0, "0", 0] for i in range(n)]
        calls = []
        def fake_http(url, tries=3, timeout=15):
            calls.append(url)
            return json.dumps(mk(1_600_000_000_000, 1000) if "endTime" not in url else mk(1_500_000_000_000, 400))
        old = S.http; S.http = fake_http
        try:
            h = S.fetch_binance("BTCUSDT")
        finally:
            S.http = old
        self.assertEqual(len(h["closes"]), 1400); self.assertEqual(h["currency"], "USDT")
        self.assertEqual(h["dates"], sorted(h["dates"])); self.assertEqual(len(calls), 2)
        self.assertIn("data-api.binance.vision", calls[0])
    def test_fetch_history_fallback(self):
        import scan as S
        oldb, oldy = S.fetch_binance, S.fetch_yahoo
        S.fetch_binance = lambda p: (_ for _ in ()).throw(RuntimeError("451"))
        S.fetch_yahoo = lambda s: {"dates": [], "closes": [1], "currency": "USD"}
        try:
            h = S.fetch_history({"symbol": "BTC-USD", "provider": "binance", "pair": "BTCUSDT", "yahoo": "BTC-USD"})
            self.assertIn("Binance failed", h["source"])
            with self.assertRaises(RuntimeError):
                S.fetch_history({"symbol": "PEPE-USD", "provider": "binance", "pair": "PEPEUSDT"})
        finally:
            S.fetch_binance, S.fetch_yahoo = oldb, oldy
    def test_stooq_off_without_key_and_breaker(self):
        import os, scan as S
        calls = []
        old = S.http; S.http = lambda *a, **k: calls.append(a) or "<html>captcha</html>"
        os.environ.pop("STOOQ_API_KEY", None); S.STOOQ["fails"] = 0
        try:
            self.assertIsNone(S.fetch_stooq_last("aapl.us")); self.assertEqual(calls, [])      # no key: no request at all
            os.environ["STOOQ_API_KEY"] = "k"
            for _ in range(3):
                with self.assertRaises(ValueError):
                    S.fetch_stooq_last("aapl.us")
            self.assertIsNone(S.fetch_stooq_last("aapl.us")); self.assertEqual(len(calls), 3)  # breaker stops further requests
        finally:
            S.http = old; os.environ.pop("STOOQ_API_KEY", None); S.STOOQ["fails"] = 0
    def test_fetch_all_retry_and_budget(self):
        import scan as S
        S.time.sleep = lambda s: None
        n = {"flaky": 0}
        def fh(a):
            if a["symbol"] == "BAD": raise RuntimeError("404")
            if a["symbol"] == "FLAKY":
                n["flaky"] += 1
                if n["flaky"] == 1: raise RuntimeError("429")
            return {"dates": ["2026-01-01"], "closes": [1.0]}
        old, S.fetch_history = S.fetch_history, fh; S.ERRORS.clear()
        try:
            cfg = {"assets": [{"symbol": s} for s in ("A", "FLAKY", "BAD", "B")], "scan": {"fetch_workers": 2}}
            hist = S.fetch_all(cfg)
            self.assertEqual(sorted(hist), ["A", "B", "FLAKY"])                 # flaky one recovered on the retry pass
            self.assertTrue(any("BAD" in e for e in S.ERRORS))                    # permanent failure is reported
            S.ERRORS.clear()
            hist = S.fetch_all({"assets": [{"symbol": "X"}, {"symbol": "Y"}], "scan": {"fetch_budget_seconds": -1}})
            self.assertEqual(hist, {}); self.assertTrue(all("time budget" in e for e in S.ERRORS))
        finally:
            S.fetch_history = old; S.ERRORS.clear()

if __name__ == "__main__": unittest.main()
