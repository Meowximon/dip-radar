"""Regenerates config.json from universe.py (assets, tiers) plus the settings below.
Run:  python make_config.py     (then upload the new config.json)"""
import json
import universe as U

A = []
SEEN = set()


def add(sym, name, cls, tier, **kw):
    if sym in SEEN:
        print("duplicate skipped:", sym)
        return
    SEEN.add(sym)
    d = {"symbol": sym, "name": name, "class": cls, "tier": tier}
    d.update({k: v for k, v in kw.items() if v})
    A.append(d)


# Core first (so a time-budget cut-off drops small caps, not indices): indices, commodities, FX, ETFs, crypto, then stocks.
for s, n, region, st in U.rows(U.INDICES, 4):
    add(s, n, "Index", region, stooq=None if st == "-" else st)
for s, n, grp in U.rows(U.COMMODITIES, 3):
    add(s, n, "Commodity", grp)
for s, n, grp in U.rows(U.CURRENCIES, 3):
    add(s, n, "Currency", grp)
for s, n, cat, isin in U.ETFS_IN_ISIN:
    add(s, n, "ETF", cat, isin=isin, bench="^NSEI")
for s, n, cat in U.rows(U.ETFS_IN, 3):
    add(s, n, "ETF", cat, bench="^NSEI")
for s, n, cat in U.rows(U.ETFS_US, 3):
    add(s, n, "ETF", cat, stooq=s.lower() + ".us", bench="^GSPC")
for tier, block in U.CRYPTO.items():
    for s, n, cg, pair, yh in U.rows(block, 5):
        add(s + "-USD", n, "Crypto", tier, bench=None if s == "BTC" else "BTC-USD", cg=cg, provider="binance", pair=pair,
            yahoo=None if yh == "-" else yh)
for tier, block in (("Blue chip", U.IN_BLUE), ("Large cap", U.IN_LARGE), ("Mid cap", U.IN_MID), ("Small cap", U.IN_SMALL)):
    for s, n in U.rows(block, 2):
        add(s + ".NS", n, "Stock (India)", tier, bench="^NSEI")
for tier, block in (("Blue chip", U.US_BLUE), ("Large cap", U.US_LARGE), ("Mid cap", U.US_MID), ("Small cap", U.US_SMALL)):
    for s, n in U.rows(block, 2):
        add(s, n, "Stock (US)", tier, bench="^RUT" if tier == "Small cap" else "^GSPC", stooq=s.lower() + ".us")

RESEARCH={"enabled":True,"lookback_days":14,"max_assets":25,"max_items_per_asset":60,"sleep_seconds":1.0,
 "channels":{"google_news":True,"yahoo_news":True,"seekingalpha":True,"sec":True,"stocktwits":True,"reddit":True,"hackernews":True,"x":False},
 "llm_provider":"auto","llm_model":"claude-sonnet-5-5","llm_model_gemini":"gemini-flash-latest","llm_model_gemini_fallback":"gemini-flash-lite-latest","llm_max_calls_per_run":12,
 "about_max_per_run":40,
 "publishers":{
  "us_top":["bloomberg.com","reuters.com","wsj.com","barrons.com","cnbc.com","marketwatch.com","ft.com"],
  "us_specialist":["fool.com","seekingalpha.com","tipranks.com","simplywall.st","247wallst.com","benzinga.com","zacks.com","investopedia.com"],
  "in_top":["economictimes.indiatimes.com","moneycontrol.com","livemint.com","business-standard.com","thehindubusinessline.com","financialexpress.com","reuters.com"],
  "in_specialist":["screener.in","tickertape.in","valueresearchonline.com","cnbctv18.com","bloombergquint.com","ndtvprofit.com","trendlyne.com"],
  "crypto":["coindesk.com","theblock.co","decrypt.co","cointelegraph.com","bloomberg.com","reuters.com"]},
 "tiers":{"top":["reuters.com","bloomberg.com","wsj.com","ft.com","cnbc.com","economictimes.indiatimes.com","livemint.com",
   "business-standard.com","moneycontrol.com","thehindubusinessline.com","barrons.com","apnews.com","bbc.com","nikkei.com","financialexpress.com","marketwatch.com"],
  "specialist":["morningstar.com","valueresearchonline.com","seekingalpha.com","fool.com","coindesk.com","theblock.co","decrypt.co",
   "cointelegraph.com","investopedia.com","finance.yahoo.com","benzinga.com","screener.in","tickertape.in","tradingview.com","thestreet.com",
   "tipranks.com","simplywall.st","247wallst.com","zacks.com","investors.com","ndtvprofit.com","cnbctv18.com","trendlyne.com"]}}
SIGNALS={"strategy_version":"dip-recovery-v1.0","engine":"rules-v1","min_dip":60,"min_quality":60,"min_hist_entry_score":55,"min_hist_samples":15,
 "min_confidence":60,"require_research":True,"atr_period":14,"stop_atr_mult":2.0,"max_risk_pct":12,"min_rr_t1":1.5,"entry_pullback_atr":0.25,
 "entry_window_days":5,"max_hold_days":63,"t1_fraction":0.5,"trail_atr_mult":2.0,"slippage_pct":0.1,"round_trip_cost_pct":0.2,
 "risk_per_trade_pct":1.0,"max_position_pct":20,"max_new_signals_per_run":3,"cooldown_days":10,"assessment_log_days":5,
 "vix_stress":30}
cfg={"thresholds":{"dip_flag":50,"strong_quality":60,"watch_quality":45,"market_wide_bench_30d":-5,
 "price_mismatch_pct":2.0,"data_error_daily_drop_pct":40,"etf_premium_max_pct":3.0},
 "research":RESEARCH,"signals":SIGNALS,
 "backtest":{"check_every_days":5,"cooldown_days":21,"round_trip_cost_pct":0.2,"horizons":[63,126,252]},
 "scan":{"fetch_workers":3,"fetch_pause_seconds":0.3,"fetch_budget_seconds":1500},
 "assets":A}
json.dump(cfg,open("config.json","w"),indent=1)
print(len(A))
