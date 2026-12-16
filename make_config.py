import json
A=[]
def add(sym,name,cls,bench=None,stooq=None,cg=None,isin=None,group=None):
    d={"symbol":sym,"name":name,"class":cls}
    for k,v in (("bench",bench),("stooq",stooq),("cg",cg),("isin",isin),("group",group)):
        if v: d[k]=v
    A.append(d)
for s,n,st in [("^NSEI","Nifty 50",None),("^BSESN","Sensex",None),("^GSPC","S&P 500","^spx"),("^NDX","Nasdaq 100","^ndx"),
 ("^DJI","Dow Jones","^dji"),("^FTSE","FTSE 100","^ukx"),("^GDAXI","DAX","^dax"),("^N225","Nikkei 225","^nkx"),
 ("^HSI","Hang Seng","^hsi"),("000001.SS","Shanghai Composite",None),("^STOXX50E","Euro Stoxx 50",None),("^VIX","VIX (US fear index)",None)]:
    add(s,n,"Index",stooq=st)
for s,n,i in [("MON100.NS","Motilal Oswal Nasdaq 100 ETF","INF247L01AP3"),("MAHKTECH.NS","Mirae Hang Seng TECH ETF","INF769K01HS7"),
 ("HNGSNGBEES.NS","Nippon Hang Seng BeES","INF204KB19I1"),("NIFTYBEES.NS","Nippon Nifty BeES",None),("GOLDBEES.NS","Nippon Gold BeES",None)]:
    add(s,n,"ETF",isin=i)
for s,n in [("SPY","SPDR S&P 500 ETF"),("QQQ","Invesco QQQ"),("EEM","iShares Emerging Markets"),("VGK","Vanguard Europe")]:
    add(s,n,"ETF",stooq=s.lower()+".us")
IN="RELIANCE TCS HDFCBANK INFY ICICIBANK HINDUNILVR ITC SBIN BHARTIARTL KOTAKBANK LT AXISBANK BAJFINANCE ASIANPAINT MARUTI SUNPHARMA TITAN ULTRACEMCO NESTLEIND WIPRO HCLTECH ONGC NTPC POWERGRID TATASTEEL M&M ADANIENT ADANIPORTS JSWSTEEL COALINDIA BAJAJFINSV TECHM INDUSINDBK HINDALCO DRREDDY CIPLA EICHERMOT GRASIM BPCL BRITANNIA DIVISLAB APOLLOHOSP HEROMOTOCO TATACONSUM SBILIFE HDFCLIFE BAJAJ-AUTO".split()
for s in IN: add(s+".NS",s,"Stock (India)",bench="^NSEI")
US="AAPL MSFT NVDA AMZN GOOGL META TSLA BRK-B AVGO LLY JPM V UNH XOM MA COST HD PG JNJ NFLX ORCL BAC ABBV CRM AMD KO WMT CVX MRK PEP TMO ADBE CSCO ACN MCD LIN ABT DIS QCOM TXN INTC CAT IBM GE PFE NKE UBER".split()
for s in US: add(s,s,"Stock (US)",bench="^GSPC",stooq=s.lower()+".us")
CR=[("BTC","Bitcoin","bitcoin"),("ETH","Ethereum","ethereum"),("BNB","BNB","binancecoin"),("XRP","XRP","ripple"),("SOL","Solana","solana"),
 ("ADA","Cardano","cardano"),("DOGE","Dogecoin","dogecoin"),("TRX","TRON","tron"),("AVAX","Avalanche","avalanche-2"),("LINK","Chainlink","chainlink"),
 ("DOT","Polkadot","polkadot"),("LTC","Litecoin","litecoin"),("BCH","Bitcoin Cash","bitcoin-cash"),("XLM","Stellar","stellar"),("ATOM","Cosmos","cosmos")]
for s,n,c in CR: add(s+"-USD",n,"Crypto",bench=None if s=="BTC" else "BTC-USD",cg=c)
for s,n in [("GC=F","Gold"),("SI=F","Silver"),("CL=F","Crude oil"),("NG=F","Natural gas"),("HG=F","Copper")]: add(s,n,"Commodity")
add("INR=X","USD/INR","Currency"); add("DX-Y.NYB","US Dollar Index","Currency")
RESEARCH={"enabled":True,"lookback_days":14,"max_assets":25,"max_items_per_asset":40,"sleep_seconds":1.0,
 "channels":{"google_news":True,"yahoo_news":True,"stocktwits":True,"reddit":True,"hackernews":True,"x":False},
 "llm_enabled":False,"llm_model":"claude-sonnet-5-5",
 "tiers":{"top":["reuters.com","bloomberg.com","wsj.com","ft.com","cnbc.com","economictimes.indiatimes.com","livemint.com",
   "business-standard.com","moneycontrol.com","thehindubusinessline.com","barrons.com","apnews.com","bbc.com","nikkei.com","cnbc.com"],
  "specialist":["morningstar.com","valueresearchonline.com","seekingalpha.com","fool.com","coindesk.com","theblock.co","decrypt.co",
   "cointelegraph.com","investopedia.com","marketwatch.com","finance.yahoo.com","benzinga.com","screener.in","tickertape.in","tradingview.com","thestreet.com"]}}
SIGNALS={"strategy_version":"dip-recovery-v1.0","engine":"rules-v1","min_dip":60,"min_quality":60,"min_hist_entry_score":55,"min_hist_samples":15,
 "min_confidence":60,"require_research":True,"atr_period":14,"stop_atr_mult":2.0,"max_risk_pct":12,"min_rr_t1":1.5,"entry_pullback_atr":0.25,
 "entry_window_days":5,"max_hold_days":63,"t1_fraction":0.5,"trail_atr_mult":2.0,"slippage_pct":0.1,"round_trip_cost_pct":0.2,
 "risk_per_trade_pct":1.0,"max_position_pct":20,"max_new_signals_per_run":3,"cooldown_days":10,"assessment_log_days":5,
 "vix_stress":30}
cfg={"thresholds":{"dip_flag":50,"strong_quality":60,"watch_quality":45,"market_wide_bench_30d":-5,
 "price_mismatch_pct":2.0,"data_error_daily_drop_pct":40,"etf_premium_max_pct":3.0},
 "research":RESEARCH,"signals":SIGNALS,
 "backtest":{"check_every_days":5,"cooldown_days":21,"round_trip_cost_pct":0.2,"horizons":[63,126,252]},
 "assets":A}
json.dump(cfg,open("config.json","w"),indent=1)
print(len(A))
