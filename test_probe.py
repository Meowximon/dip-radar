import json, unittest
import probe

def fake(url, headers=None, data=None, timeout=25):
    if "nsearchives" in url and "20" in url and url.endswith("0000.csv.zip"):
        ok = url.count("0") % 2 == 0
        return (200, b"PK\x03\x04abc", "application/zip", 5, None) if ok else (404, b"not found", "", 5, "HTTP 404")
    if "stooq" in url:
        return 200, b"<html>captcha</html>", "text/html", 7, None
    if "api.binance.com" in url:
        return 451, b'{"msg":"Service unavailable from a restricted location"}', "", 9, "HTTP 451"
    if "frankfurter" in url:
        return 200, json.dumps({"rates": {"INR": 83.1}}).encode(), "application/json", 8, None
    if "dexscreener" in url:
        return 200, json.dumps({"pairs": [{"a": 1}]}).encode(), "application/json", 8, None
    return None, b"", "", 5, "timeout"

class P(unittest.TestCase):
    def test_skips_without_keys(self):
        t = probe.build_tests({})
        self.assertTrue(any(x.get("skip") for x in t)); self.assertFalse(any(x["id"].startswith("fred_") for x in t))
    def test_new_source_probes_present(self):
        ids = {x["id"] for x in probe.build_tests({})}
        for k in ("google_news_publishers", "sec_tickers", "sec_submissions", "seekingalpha_feed", "wikipedia_summary", "gemini_free"):
            self.assertIn(k, ids)
        self.assertTrue(next(x for x in probe.build_tests({}) if x["id"] == "gemini_free").get("skip"))
        g = next(x for x in probe.build_tests({"GEMINI_API_KEY": "k"}) if x["id"] == "gemini_free")
        self.assertTrue(g["url"].startswith("https://generativelanguage")); self.assertEqual(g["headers"]["x-goog-api-key"], "k"); self.assertGreaterEqual(g["timeout"], 60)
    def test_keys_enable_tests(self):
        t = probe.build_tests({"FRED_API_KEY": "k", "STOOQ_API_KEY": "s", "COINGECKO_DEMO_KEY": "c"})
        self.assertTrue(any(x["id"] == "fred_DCOILWTICO" for x in t)); self.assertTrue(any(x["id"] == "stooq_key_gold" for x in t))
    def test_results_and_summary(self):
        probe.time.sleep = lambda s: None
        rows = probe.summarise(probe.run_tests(probe.build_tests({}), fetcher=fake))
        by = {r["id"]: r for r in rows}
        self.assertEqual(by["stooq_nokey"]["result"], "BAD DATA")          # HTML instead of CSV is caught
        self.assertEqual(by["binance_main_api"]["result"], "FAILED"); self.assertIn("451", by["binance_main_api"]["note"])
        self.assertEqual(by["frankfurter_v2"]["result"], "OK"); self.assertEqual(by["dexscreener"]["result"], "OK")
        self.assertEqual(by["amfi_nav"]["result"], "FAILED")                # timeout reported, not hidden
        self.assertEqual(sum(1 for r in rows if r["id"].startswith("nse_udiff")), 1)
        md = probe.to_markdown(rows, "2026-12-20 00:00"); self.assertIn("provider probe", md); self.assertIn("probes OK", md)
if __name__ == "__main__": unittest.main()
