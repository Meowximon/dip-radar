import json, math, os, random, tempfile, unittest
from datetime import datetime, timedelta, timezone
import sec, llm, research as R, scan, engine

CFG = json.load(open("config.json"))

SUB = {"cik": "78003", "name": "PFIZER INC", "sicDescription": "Pharmaceutical Preparations", "exchanges": ["NYSE"], "stateOfIncorporation": "DE",
       "fiscalYearEnd": "1231", "website": "", "filings": {"recent": {
           "form": ["8-K", "4", "10-Q", "8-K", "8-K"], "filingDate": ["2026-12-15", "2026-12-14", "2026-11-04", "2026-12-10", "2026-06-01"],
           "accessionNumber": ["0000078003-26-000101", "0000078003-26-000100", "0000078003-26-000090", "0000078003-26-000099", "0000078003-26-000050"],
           "items": ["2.02,9.01", "", "", "5.02,2.06", "8.01"]}}}
INDEX_HTML = """<table><tr><td>1</td><td>8-K</td><td><a href="/Archives/edgar/data/78003/000007800326000101/pfe-8k.htm">pfe-8k.htm</a></td><td>8-K</td></tr>
<tr><td>2</td><td>EX-99.1</td><td><a href="/Archives/edgar/data/78003/000007800326000101/pfe-ex991.htm">pfe-ex991.htm</a></td><td>EX-99.1</td></tr></table>"""
RELEASE = ("<html><body><p>Pfizer reports fourth-quarter results. Revenue decreased 7% to $17.6 billion compared with the prior year, driven by lower COVID products. "
           "Diluted earnings per share were $0.61. The company now expects full-year 2027 revenue of $59 billion to $62 billion, below prior guidance of $63 billion. "
           "Certain statements are forward-looking statements and safe harbor provisions apply to them. Operating expenses declined 4% as cost savings continued.</p></body></html>")

class Sec(unittest.TestCase):
    def test_parse_filter_and_items(self):
        meta, fl = sec.parse_submissions(SUB, days=21, today=datetime(2026, 12, 20).date())
        self.assertEqual([f["form"] for f in fl], ["8-K", "8-K"])                 # Form 4 and old filings excluded
        it = sec.filing_item("Pfizer", fl[1])
        self.assertIn("Executive or director change", it["title"]); self.assertEqual(it["stance"], -1); self.assertIn("impairment", it["red_flags"])
        self.assertEqual(it["tier"], "Official filing"); self.assertTrue(it["link"].startswith("https://www.sec.gov/Archives/edgar/data/78003/"))
        self.assertEqual(meta["sic"], "Pharmaceutical Preparations")
    def test_exhibit_and_summary(self):
        self.assertTrue(sec.find_exhibit_url(INDEX_HTML, "78003", "x").endswith("pfe-ex991.htm"))
        text = sec.html_to_text(RELEASE); self.assertNotIn("<p>", text)
        s = sec.extractive_summary(text)
        joined = " ".join(s); self.assertIn("$17.6 billion", joined); self.assertIn("expects full-year 2027", joined); self.assertNotIn("forward-looking", joined)
    def test_company_filings_with_mocks(self):
        calls = []
        def fake_get(url, timeout=20):
            calls.append(url)
            if "company_tickers" in url: return json.dumps({"0": {"cik_str": 78003, "ticker": "PFE", "title": "Pfizer"}})
            if "submissions" in url: return json.dumps(SUB)
            if url.endswith("-index.htm"): return INDEX_HTML
            return RELEASE
        old = sec.get; sec.get = fake_get; sec._CIK.clear()
        try:
            res = sec.company_filings("PFE", "Pfizer", days=3650)
            self.assertEqual(res["releases"][0]["date"], "2026-12-15"); self.assertGreaterEqual(len(res["items"]), 2)
            self.assertIsNone(sec.cik_for("ZZZZ"))
        finally:
            sec.get = old
    def test_budget_stops_requests(self):
        sec.BUDGET["left"] = 0
        with self.assertRaises(RuntimeError): sec.get("https://www.sec.gov/files/company_tickers.json")
        sec.BUDGET["left"] = 120

class Retry(unittest.TestCase):
    SRC = Llm.SRC if False else [{"title": "Pfizer cuts 2027 guidance", "source": "Reuters", "tier": "Top-rated outlet", "date": "2026-12-15", "link": "l1", "snippet": ""},
                                 {"title": "Goldman lowers target", "source": "TipRanks", "tier": "Specialist / independent", "date": "2026-12-16", "link": "l2", "snippet": ""}]
    GOOD = json.dumps({"why_fell": "x [0]", "timeline": [], "pros": [{"point": "p", "src": [0]}], "cons": [], "risks": [], "watch": [], "evidence": "medium"})
    def run(self, fn):
        import urllib.error
        llm.time.sleep = lambda s: None
        old = llm.call_gemini; llm.call_gemini = fn
        a, row = {"name": "Pfizer", "symbol": "PFE"}, {"ret30": -10, "dd52": -20}
        st = {"calls": 0, "errors": [], "stop": False}; cache = {}
        try:
            return llm.summarize(a, row, self.SRC, None, CFG, {"GEMINI_API_KEY": "k"}, cache, st), st
        finally:
            llm.call_gemini = old
    def test_503_is_retried_then_succeeds(self):
        import urllib.error
        n = []
        def f(prompt, key, model):
            n.append(model)
            if len(n) < 3: raise urllib.error.HTTPError("u", 503, "overloaded", {}, None)
            return self.GOOD
        res, st = self.run(f)
        self.assertEqual(len(n), 3); self.assertIsNotNone(res); self.assertFalse(st["stop"])
    def test_persistent_503_falls_back_to_lite_model(self):
        import urllib.error
        seen = []
        def f(prompt, key, model):
            seen.append(model)
            if "lite" not in model: raise urllib.error.HTTPError("u", 503, "overloaded", {}, None)
            return self.GOOD
        res, st = self.run(f)
        self.assertEqual(res["model"], CFG["research"]["llm_model_gemini_fallback"]); self.assertEqual(seen[:3], [CFG["research"]["llm_model_gemini"]] * 3)
    def test_all_models_down_reports_reason(self):
        import urllib.error
        def f(prompt, key, model): raise urllib.error.HTTPError("u", 503, "overloaded", {}, None)
        res, st = self.run(f)
        self.assertIsNone(res); self.assertIn("HTTP 503", st["reason"]); self.assertIn("fallback", st["reason"]); self.assertFalse(st["stop"])
    def test_quota_error_stops_immediately(self):
        import urllib.error
        n = []
        def f(prompt, key, model):
            n.append(1); raise urllib.error.HTTPError("u", 429, "quota", {}, None)
        res, st = self.run(f)
        self.assertEqual(len(n), 1); self.assertTrue(st["stop"])
    def test_publisher_chips_merge_same_site(self):
        now = datetime.now(timezone.utc).isoformat(timespec="minutes")
        mk = lambda src, dom, t: {"channel": "news", "title": "Bitcoin " + t, "source": src, "domain": dom, "link": t, "date": now, "snippet": ""}
        res = R.analyse({"symbol": "BTC-USD", "name": "Bitcoin", "class": "Crypto"}, {"ret30": -5.0, "cause": "market-wide", "verdict": "Watch"},
                        [mk("finance.yahoo.com", "finance.yahoo.com", "a"), mk("Yahoo Finance", "finance.yahoo.com", "b"), mk("Yahoo Finance UK", "uk.finance.yahoo.com", "c"), mk("CoinDesk", "coindesk.com", "d")], {}, CFG)
        names = {p["source"]: p["n"] for p in res["publishers"]}
        self.assertEqual(names["Yahoo Finance"], 3); self.assertEqual(len(names), 2)

class Relevance(unittest.TestCase):
    A = {"symbol": "BTC-USD", "name": "Bitcoin", "class": "Crypto"}
    def mk(self, title, snippet=""):
        return {"channel": "news", "title": title, "source": "X", "domain": "x.com", "link": title, "date": datetime.now(timezone.utc).isoformat(timespec="minutes"), "snippet": snippet}
    def test_offtopic_items_never_become_red_flags_or_cons(self):
        items = [self.mk("Crypto Stocks Cap Brutal Year of Hacks, AI Fears and Politics"), self.mk("Sector Update: Financial Stocks Higher Late Afternoon"),
                 self.mk("Bitcoin slips below $46k after $900M in weekly ETF outflows"), self.mk("BTC rebounds as buyers return, analysts upgrade targets")]
        res = R.analyse(self.A, {"ret30": -10.0, "cause": "market-wide", "verdict": "Watch"}, items, {}, CFG)
        self.assertEqual(res["why"]["red_flags"], []); self.assertEqual(res["n_offtopic"], 2)
        titles = [x["title"] for x in res["cons"] + res["pros"]]
        self.assertNotIn("Crypto Stocks Cap Brutal Year of Hacks, AI Fears and Politics", titles)
        self.assertTrue(any("outflows" in x["title"] for x in res["cons"])); self.assertTrue(any("BTC rebounds" in x["title"] for x in res["pros"]))
        self.assertEqual(sum(1 for i in res["items"] if not i["relevant"]), 2)             # kept, but flagged as general news
    def test_indices_accept_general_news(self):
        idx = {"symbol": "^GSPC", "name": "S&P 500", "class": "Index"}
        res = R.analyse(idx, {"ret30": -5.0, "cause": "market-level move", "verdict": "Watch"}, [self.mk("Wall Street slumps as yields jump")], {}, CFG)
        self.assertEqual(res["n_offtopic"], 0)
    def test_name_keys(self):
        self.assertIn("pfizer", R.name_keys({"symbol": "PFE", "name": "Pfizer", "class": "Stock (US)"})); self.assertIn("pfe", R.name_keys({"symbol": "PFE", "name": "Pfizer", "class": "Stock (US)"}))
        k = R.name_keys({"symbol": "TATASTEEL.NS", "name": "Tata Steel", "class": "Stock (India)"}); self.assertIn("tata steel", k); self.assertNotIn("tata", k)

class Llm(unittest.TestCase):
    SRC = [{"title": "Pfizer cuts 2027 guidance", "source": "Reuters", "tier": "Top-rated outlet", "date": "2026-12-15", "link": "l1", "snippet": ""},
           {"title": "Goldman lowers target", "source": "TipRanks", "tier": "Specialist / independent", "date": "2026-12-16", "link": "l2", "snippet": ""}]
    def test_validation_drops_uncited_and_strips_html(self):
        raw = 'ok {"why_fell":"<b>Guidance cut</b> [0]","timeline":[{"date":"2026-12-15","event":"Cut guidance","src":[0]},{"date":"","event":"Invented","src":[9]}],' \
              '"pros":[{"point":"Cheap now","src":[1]},{"point":"No source","src":[]}],"cons":[],"risks":[{"point":"More cuts","src":[0,1]}],"watch":["Q1 results"],"evidence":"high"}'
        d = llm.parse_validate(raw, 2)
        self.assertEqual(d["why_fell"], "Guidance cut [0]"); self.assertEqual(len(d["timeline"]), 1); self.assertEqual(len(d["pros"]), 1)
        self.assertEqual(d["risks"][0]["src"], [0, 1]); self.assertEqual(d["evidence"], "high")
        self.assertEqual(llm.parse_validate('{"evidence":"bogus"}', 2)["evidence"], "low")
    def test_prompt_marks_sources_untrusted_and_includes_filing(self):
        p = llm.build_prompt({"name": "Pfizer", "symbol": "PFE"}, {"ret30": -12.0, "dd52": -20.0}, self.SRC, "Revenue decreased 7%")
        self.assertIn("UNTRUSTED", p); self.assertIn("[0]", p); self.assertIn("Revenue decreased 7%", p); self.assertIn("Do not give buy/sell advice", p)
    def test_provider_choice(self):
        self.assertIsNone(llm.pick_provider(CFG, {}))
        self.assertEqual(llm.pick_provider(CFG, {"GEMINI_API_KEY": "k"}), "gemini")
        self.assertEqual(llm.pick_provider(CFG, {"ANTHROPIC_API_KEY": "k"}), "anthropic")
        c2 = json.loads(json.dumps(CFG)); c2["research"]["llm_provider"] = "none"
        self.assertIsNone(llm.pick_provider(c2, {"GEMINI_API_KEY": "k"}))
    def test_cache_budget_and_quota_stop(self):
        calls = []
        good = json.dumps({"why_fell": "x [0]", "timeline": [], "pros": [{"point": "p", "src": [0]}], "cons": [], "risks": [], "watch": [], "evidence": "medium"})
        old = llm.call_gemini; llm.call_gemini = lambda prompt, key, model: calls.append(1) or good
        a, row, env, cache = {"name": "Pfizer", "symbol": "PFE"}, {"ret30": -10, "dd52": -20}, {"GEMINI_API_KEY": "k"}, {}
        state = {"calls": 0, "errors": [], "stop": False}
        try:
            r1 = llm.summarize(a, row, self.SRC, None, CFG, env, cache, state); r2 = llm.summarize(a, row, self.SRC, None, CFG, env, cache, state)
            self.assertFalse(r1["cached"]); self.assertTrue(r2["cached"]); self.assertEqual(len(calls), 1)      # second call served from cache
            import urllib.error
            def boom(prompt, key, model): raise urllib.error.HTTPError("u", 429, "quota", {}, None)
            llm.call_gemini = boom
            other = [dict(s, link=s["link"] + "x") for s in self.SRC]
            self.assertIsNone(llm.summarize(a, row, other, None, CFG, env, cache, state)); self.assertTrue(state["stop"])
            self.assertIsNone(llm.summarize(a, row, [dict(s, link=s["link"] + "y") for s in self.SRC], None, CFG, env, cache, state))   # stopped: no further calls
            st2 = {"calls": 0, "errors": [], "stop": False}
            self.assertIsNone(llm.summarize(a, row, self.SRC[:1], None, CFG, env, {}, st2)); self.assertIn("at least 2", st2["reason"])      # too little to summarise
            st3 = {"calls": 12, "errors": [], "stop": False}
            self.assertIsNone(llm.summarize(a, row, [dict(s, link=s["link"] + "z") for s in self.SRC], None, CFG, env, {}, st3)); self.assertIn("per-run limit", st3["reason"])
            st4 = {"calls": 0, "errors": [], "stop": False}
            self.assertIsNone(llm.summarize(a, row, self.SRC, None, CFG, {}, {}, st4)); self.assertIn("no GEMINI_API_KEY", st4["reason"])
        finally:
            llm.call_gemini = old

class ResearchUpgrade(unittest.TestCase):
    def test_snippet_kept_only_when_real(self):
        xml = """<rss><channel><item><title>Pfizer cuts guidance - Reuters</title><link>https://n/1</link><pubDate>Mon, 14 Dec 2026 10:00:00 GMT</pubDate>
        <source url="https://www.reuters.com">Reuters</source><description>&lt;a href="x"&gt;Pfizer cuts guidance&lt;/a&gt; Reuters</description></item>
        <item><title>Why Pfizer stock keeps dropping - The Motley Fool</title><link>https://www.fool.com/a</link><pubDate>Mon, 14 Dec 2026 10:00:00 GMT</pubDate>
        <source url="https://www.fool.com">The Motley Fool</source><description>Pfizer cut guidance yesterday and Wall Street reacted today as investors worried about the patent cliff.</description></item></channel></rss>"""
        items = R.parse_rss(xml, "news")
        self.assertEqual(items[0]["snippet"], ""); self.assertIn("patent cliff", items[1]["snippet"])
    def test_publisher_queries_by_region(self):
        us = R.publisher_queries({"class": "Stock (US)", "name": "Pfizer", "symbol": "PFE"}, CFG)
        self.assertEqual(len(us), 2); self.assertIn("site:bloomberg.com", us[0]); self.assertIn("site:fool.com", us[1])
        ind = R.publisher_queries({"class": "Stock (India)", "name": "Reliance Industries", "symbol": "RELIANCE.NS"}, CFG)
        self.assertIn("site:moneycontrol.com", ind[0])
        cr = R.publisher_queries({"class": "Crypto", "name": "Bitcoin", "symbol": "BTC-USD"}, CFG); self.assertIn("site:coindesk.com", cr[0])
    def test_analyse_detail_fields(self):
        now = datetime.now(timezone.utc).isoformat(timespec="minutes")
        items = [{"channel": "news", "title": "Pfizer cuts 2027 guidance, shares fall", "source": "Reuters", "domain": "reuters.com", "link": "l1", "date": now, "snippet": "Profit guidance lowered."},
                 {"channel": "news", "title": "Pfizer downgrade: Goldman price target cut to $24", "source": "TipRanks", "domain": "tipranks.com", "link": "l2", "date": now, "snippet": ""},
                 {"channel": "news", "title": "Argus upgrades Pfizer to buy rating, sees recovery", "source": "TipRanks", "domain": "tipranks.com", "link": "l3", "date": now, "snippet": ""},
                 {"channel": "news", "title": "SEC probe into Pfizer unit", "source": "Bloomberg", "domain": "bloomberg.com", "link": "l4", "date": now, "snippet": ""},
                 {"channel": "sec", "title": "Pfizer filed a 8-K: Executive or director change", "source": "SEC EDGAR", "domain": "sec.gov", "link": "l5", "date": now[:10] + "T00:00",
                  "tier": "Official filing", "stance": -1, "themes": ["Company event"], "red_flags": ["impairment"], "snippet": "Official filing."}]
        R.EXTRAS["PFE"] = {"meta": {"sic": "Pharma"}, "releases": [{"date": "2026-12-15", "url": "u", "summary": ["Revenue decreased 7%."], "text": "full"}]}
        res = R.analyse({"symbol": "PFE", "name": "Pfizer", "class": "Stock (US)"}, {"ret30": -12.0, "cause": "Asset-specific (higher risk)", "verdict": "Watch"}, items, {}, CFG)
        self.assertTrue(res["available"]); self.assertGreaterEqual(len(res["cons"]), 2); self.assertTrue(res["pros"])
        self.assertTrue(any("impairment" in x["theme"].lower() for x in res["risks_news"])); self.assertGreaterEqual(len(res["timeline"]), 4)
        self.assertEqual(res["publishers"][0]["source"], "TipRanks"); self.assertEqual(res["evidence"], "moderate")
        self.assertIn("Revenue decreased 7%", res["why"]["headline"]); self.assertEqual(res["_release_text"], "full"); self.assertEqual(res["sec"]["n_filings"], 1)
        self.assertEqual(max(i["weight"] for i in R.prepare(items, CFG) if i["channel"] == "sec") >= 3.5, True)

def series(seed, n=300, drift=0.0004):
    random.seed(seed); c = [100.0]
    for _ in range(n - 1): c.append(c[-1] * math.exp(random.gauss(drift, 0.012)))
    end = datetime(2026, 12, 18); d = [(end - timedelta(days=n - 1 - i)).strftime("%Y-%m-%d") for i in range(n)]
    return {"dates": d, "closes": c, "opens": c, "highs": [x * 1.01 for x in c], "lows": [x * 0.99 for x in c], "vols": [1000.0] * (n - 1) + [2500.0]}

class Stats(unittest.TestCase):
    def test_volume_ratio_uses_last_completed_session(self):
        h = series(1)
        st = scan.asset_stats(h, None, "2026-12-19")           # last bar (12-18) is complete: ratio 2.5
        self.assertEqual(st["vr"], 2.5); self.assertEqual(st["d"], "2026-12-18")
        st2 = scan.asset_stats(h, None, "2026-12-18")          # that bar is "today" (incomplete): use the previous one instead
        self.assertEqual(st2["d"], "2026-12-17"); self.assertEqual(st2["vr"], 1.0)
        self.assertLessEqual(st["lo52"], st["hi52"]); self.assertLessEqual(st["mdd"], 0)
    def test_beta_of_series_against_itself_is_one(self):
        h = series(2); self.assertEqual(scan.asset_stats(h, h, "2026-12-19")["beta"], 1.0)
    def test_peers_pick_the_correlated_asset(self):
        base = series(3); noise = series(9)
        twin = dict(base, closes=[x * 2 for x in base["closes"]])
        rows = [{"symbol": s, "name": s, "class": "Stock (US)", "verdict": v, "ret30": -5.0} for s, v in (("A", "Watch"), ("TWIN", "No dip"), ("NOISE", "No dip"))]
        peers = scan.build_peers(rows, {"A": base, "TWIN": twin, "NOISE": noise})
        self.assertEqual(peers["A"][0]["symbol"], "TWIN"); self.assertGreater(peers["A"][0]["corr"], 0.99)

class About(unittest.TestCase):
    def test_wikipedia_about_validation_and_cache(self):
        tmp = tempfile.mkdtemp(); engine.HERE = tmp; os.makedirs(os.path.join(tmp, "docs"))
        calls = []
        def fake(url, headers=None, timeout=12):
            calls.append(url)
            if "search/title" in url:
                return json.dumps({"pages": [{"key": "Mercury_(planet)" if "Mercury" in url else "Pfizer"}]})
            if "Mercury" in url:
                return json.dumps({"extract": "Mercury is the smallest planet.", "type": "standard"})
            return json.dumps({"extract": "Pfizer Inc. is an American multinational pharmaceutical and biotechnology corporation.", "title": "Pfizer", "type": "standard",
                               "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Pfizer"}}, "description": "pharma"})
        old = engine.R.http_get; engine.R.http_get = fake; engine.time.sleep = lambda s: None
        rows = [{"symbol": "PFE", "name": "Pfizer", "verdict": "Watch", "dip": 60}, {"symbol": "MERC", "name": "Mercury Systems", "verdict": "No dip", "dip": 10}]
        try:
            c = engine.about_stage(CFG, rows, {"PFE": {"sec": {"meta": {"sic": "Pharmaceutical Preparations", "exchanges": ["NYSE"]}}}}, [], "2026-12-19")
            self.assertIn("multinational", c["PFE"]["text"]); self.assertIn("wikipedia.org", c["PFE"]["url"]); self.assertEqual(c["PFE"]["license"], "CC BY-SA 4.0")
            self.assertEqual(c["PFE"]["facts"]["Industry (SEC SIC)"], "Pharmaceutical Preparations")
            self.assertIsNone(c["MERC"]["text"])                    # wrong page (planet) rejected by the name check
            n = len(calls); engine.about_stage(CFG, rows, {}, [], "2026-12-20")
            self.assertEqual(len(calls), n)                         # cached: no new lookups
        finally:
            engine.R.http_get = old
if __name__ == "__main__": unittest.main()
