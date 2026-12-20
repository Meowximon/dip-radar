"""Dip Radar asset universe. Edit this file, then run: python make_config.py  (it regenerates config.json).

TIERS ARE MY CLASSIFICATION, NOT LIVE DATA.
They follow the usual rank bands: Blue chip = long-established market leaders (roughly the Nifty 50 / Dow-and-mega-cap
group), Large cap = the rest of the top ~100, Mid cap = roughly rank 100-250, Small cap = roughly rank 250-500.
Index membership and rankings change at every rebalance, so some names will be in the wrong tier. A wrong or renamed
ticker is simply skipped by the scanner and listed under Settings > Last scan problems; nothing else breaks.
One line per asset:  SYMBOL|Display name
"""

IN_BLUE = """RELIANCE|Reliance Industries
TCS|Tata Consultancy Services
HDFCBANK|HDFC Bank
ICICIBANK|ICICI Bank
INFY|Infosys
BHARTIARTL|Bharti Airtel
SBIN|State Bank of India
ITC|ITC Limited
HINDUNILVR|Hindustan Unilever
LT|Larsen & Toubro
KOTAKBANK|Kotak Mahindra Bank
AXISBANK|Axis Bank
BAJFINANCE|Bajaj Finance
MARUTI|Maruti Suzuki
SUNPHARMA|Sun Pharma
TITAN|Titan Company
ULTRACEMCO|UltraTech Cement
ASIANPAINT|Asian Paints
NESTLEIND|Nestle India
HCLTECH|HCLTech
WIPRO|Wipro
NTPC|NTPC
POWERGRID|Power Grid Corporation
ONGC|ONGC
TATASTEEL|Tata Steel
M&M|Mahindra & Mahindra
ADANIENT|Adani Enterprises
ADANIPORTS|Adani Ports
JSWSTEEL|JSW Steel
COALINDIA|Coal India
BAJAJFINSV|Bajaj Finserv
TECHM|Tech Mahindra
INDUSINDBK|IndusInd Bank
HINDALCO|Hindalco
DRREDDY|Dr Reddy's Laboratories
CIPLA|Cipla
EICHERMOT|Eicher Motors
GRASIM|Grasim Industries
APOLLOHOSP|Apollo Hospitals
TATACONSUM|Tata Consumer Products
SBILIFE|SBI Life Insurance
HDFCLIFE|HDFC Life Insurance
BAJAJ-AUTO|Bajaj Auto
ETERNAL|Eternal (Zomato)
TRENT|Trent
BEL|Bharat Electronics
SHRIRAMFIN|Shriram Finance
JIOFIN|Jio Financial Services
INDIGO|InterGlobe Aviation (IndiGo)
MAXHEALTH|Max Healthcare"""

IN_LARGE = """ADANIGREEN|Adani Green Energy
ADANIPOWER|Adani Power
ADANIENSOL|Adani Energy Solutions
AMBUJACEM|Ambuja Cements
BAJAJHLDNG|Bajaj Holdings
BANKBARODA|Bank of Baroda
BOSCHLTD|Bosch
BPCL|Bharat Petroleum
BRITANNIA|Britannia Industries
CANBK|Canara Bank
CGPOWER|CG Power
CHOLAFIN|Cholamandalam Investment
DABUR|Dabur India
DIVISLAB|Divi's Laboratories
DLF|DLF
DMART|Avenue Supermarts (DMart)
GAIL|GAIL India
GODREJCP|Godrej Consumer Products
HAVELLS|Havells India
HEROMOTOCO|Hero MotoCorp
HAL|Hindustan Aeronautics
HDFCAMC|HDFC Asset Management
HYUNDAI|Hyundai Motor India
ICICIGI|ICICI Lombard
ICICIPRULI|ICICI Prudential Life
INDHOTEL|Indian Hotels Company
IOC|Indian Oil Corporation
IRCTC|IRCTC
IRFC|Indian Railway Finance Corporation
JINDALSTEL|Jindal Steel & Power
LICI|Life Insurance Corporation of India
LODHA|Macrotech Developers (Lodha)
LTIM|LTIMindtree
MARICO|Marico
MOTHERSON|Samvardhana Motherson
NAUKRI|Info Edge (Naukri)
NHPC|NHPC
PIDILITIND|Pidilite Industries
PFC|Power Finance Corporation
PNB|Punjab National Bank
POLYCAB|Polycab India
RECLTD|REC Limited
SIEMENS|Siemens India
SRF|SRF
SWIGGY|Swiggy
TATAPOWER|Tata Power
TMPV|Tata Motors Passenger Vehicles
TORNTPHARM|Torrent Pharmaceuticals
TVSMOTOR|TVS Motor Company
UNIONBANK|Union Bank of India
VBL|Varun Beverages
VEDL|Vedanta
ZYDUSLIFE|Zydus Lifesciences
ABB|ABB India
BHEL|Bharat Heavy Electricals"""

IN_MID = """ABCAPITAL|Aditya Birla Capital
ACC|ACC
ALKEM|Alkem Laboratories
APLAPOLLO|APL Apollo Tubes
ASHOKLEY|Ashok Leyland
ASTRAL|Astral
AUBANK|AU Small Finance Bank
AUROPHARMA|Aurobindo Pharma
BALKRISIND|Balkrishna Industries
BANDHANBNK|Bandhan Bank
BANKINDIA|Bank of India
BDL|Bharat Dynamics
BHARATFORG|Bharat Forge
BIOCON|Biocon
BSE|BSE Limited
COFORGE|Coforge
COLPAL|Colgate-Palmolive India
CONCOR|Container Corporation of India
CUMMINSIND|Cummins India
DALBHARAT|Dalmia Bharat
DIXON|Dixon Technologies
ESCORTS|Escorts Kubota
EXIDEIND|Exide Industries
FEDERALBNK|Federal Bank
FORTIS|Fortis Healthcare
GLENMARK|Glenmark Pharmaceuticals
GMRAIRPORT|GMR Airports
GODREJPROP|Godrej Properties
HINDPETRO|Hindustan Petroleum
HINDZINC|Hindustan Zinc
HUDCO|HUDCO
IDEA|Vodafone Idea
IDFCFIRSTB|IDFC First Bank
IGL|Indraprastha Gas
INDIANB|Indian Bank
INDUSTOWER|Indus Towers
IPCALAB|IPCA Laboratories
JKCEMENT|JK Cement
JSWENERGY|JSW Energy
JUBLFOOD|Jubilant FoodWorks
KALYANKJIL|Kalyan Jewellers
KPITTECH|KPIT Technologies
LAURUSLABS|Laurus Labs
LICHSGFIN|LIC Housing Finance
LTF|L&T Finance
LUPIN|Lupin
M&MFIN|Mahindra & Mahindra Financial Services
MANKIND|Mankind Pharma
MAZDOCK|Mazagon Dock Shipbuilders
MCX|Multi Commodity Exchange
MFSL|Max Financial Services
MPHASIS|Mphasis
MRF|MRF
MUTHOOTFIN|Muthoot Finance
NMDC|NMDC
NYKAA|FSN E-Commerce (Nykaa)
OBEROIRLTY|Oberoi Realty
OFSS|Oracle Financial Services Software
OIL|Oil India
PAGEIND|Page Industries
PATANJALI|Patanjali Foods
PAYTM|One97 Communications (Paytm)
PERSISTENT|Persistent Systems
PETRONET|Petronet LNG
PHOENIXLTD|Phoenix Mills
PIIND|PI Industries
POLICYBZR|PB Fintech (Policybazaar)
PRESTIGE|Prestige Estates Projects
RVNL|Rail Vikas Nigam
SAIL|Steel Authority of India
SBICARD|SBI Cards and Payment Services
SHREECEM|Shree Cement
SOLARINDS|Solar Industries India
SONACOMS|Sona BLW Precision Forgings
SUNDARMFIN|Sundaram Finance
SUPREMEIND|Supreme Industries
SUZLON|Suzlon Energy
SYNGENE|Syngene International
TATACOMM|Tata Communications
TATAELXSI|Tata Elxsi
TATATECH|Tata Technologies
TIINDIA|Tube Investments of India
TORNTPOWER|Torrent Power
UPL|UPL
UNOMINDA|Uno Minda
VOLTAS|Voltas
WAAREEENER|Waaree Energies
YESBANK|Yes Bank
COCHINSHIP|Cochin Shipyard
CDSL|Central Depository Services
ANGELONE|Angel One
IREDA|Indian Renewable Energy Development Agency
OLAELEC|Ola Electric Mobility"""

IN_SMALL = """AARTIIND|Aarti Industries
AFFLE|Affle India
AJANTPHARM|Ajanta Pharma
AMBER|Amber Enterprises
ANANDRATHI|Anand Rathi Wealth
APTUS|Aptus Value Housing Finance
BSOFT|Birlasoft
CAMS|Computer Age Management Services
CASTROLIND|Castrol India
CEATLTD|CEAT
CENTRALBK|Central Bank of India
CESC|CESC
CHAMBLFERT|Chambal Fertilisers
CROMPTON|Crompton Greaves Consumer Electricals
DEEPAKNTR|Deepak Nitrite
DEVYANI|Devyani International
EIDPARRY|EID Parry India
ENGINERSIN|Engineers India
FINCABLES|Finolex Cables
FSL|Firstsource Solutions
GRANULES|Granules India
GSPL|Gujarat State Petronet
HFCL|HFCL
IEX|Indian Energy Exchange
IRCON|IRCON International
JBCHEPHARM|JB Chemicals & Pharmaceuticals
JKTYRE|JK Tyre & Industries
JMFINANCIL|JM Financial
KAJARIACER|Kajaria Ceramics
KEC|KEC International
KIMS|Krishna Institute of Medical Sciences
KNRCON|KNR Constructions
LATENTVIEW|Latent View Analytics
LEMONTREE|Lemon Tree Hotels
MANAPPURAM|Manappuram Finance
MGL|Mahanagar Gas
NATCOPHARM|Natco Pharma
NAVINFLUOR|Navin Fluorine International
NBCC|NBCC India
NCC|NCC Limited
NLCINDIA|NLC India
PNBHOUSING|PNB Housing Finance
POONAWALLA|Poonawalla Fincorp
RADICO|Radico Khaitan
RAILTEL|RailTel Corporation
REDINGTON|Redington
RITES|RITES
SJVN|SJVN
SONATSOFTW|Sonata Software
STARHEALTH|Star Health and Allied Insurance
TANLA|Tanla Platforms
TRIDENT|Trident
TRITURBINE|Triveni Turbine
UJJIVANSFB|Ujjivan Small Finance Bank
WELCORP|Welspun Corp
ZEEL|Zee Entertainment
ZENSARTECH|Zensar Technologies"""

US_BLUE = """AAPL|Apple
MSFT|Microsoft
NVDA|Nvidia
AMZN|Amazon
GOOGL|Alphabet (Google)
META|Meta Platforms
TSLA|Tesla
BRK-B|Berkshire Hathaway
AVGO|Broadcom
LLY|Eli Lilly
JPM|JPMorgan Chase
V|Visa
UNH|UnitedHealth
XOM|Exxon Mobil
MA|Mastercard
COST|Costco
HD|Home Depot
PG|Procter & Gamble
JNJ|Johnson & Johnson
WMT|Walmart
NFLX|Netflix
ORCL|Oracle
BAC|Bank of America
KO|Coca-Cola
CVX|Chevron
PEP|PepsiCo
MCD|McDonald's
DIS|Disney
IBM|IBM
CAT|Caterpillar
GS|Goldman Sachs
AXP|American Express
HON|Honeywell
AMGN|Amgen
CSCO|Cisco
MRK|Merck
NKE|Nike
VZ|Verizon
TRV|Travelers
CRM|Salesforce"""

US_LARGE = """ABBV|AbbVie
AMD|Advanced Micro Devices
TMO|Thermo Fisher Scientific
ADBE|Adobe
ACN|Accenture
LIN|Linde
ABT|Abbott Laboratories
QCOM|Qualcomm
TXN|Texas Instruments
INTC|Intel
GE|GE Aerospace
PFE|Pfizer
UBER|Uber
PM|Philip Morris International
T|AT&T
CMCSA|Comcast
WFC|Wells Fargo
MS|Morgan Stanley
C|Citigroup
BLK|BlackRock
SCHW|Charles Schwab
SPGI|S&P Global
AMAT|Applied Materials
MU|Micron Technology
LRCX|Lam Research
KLAC|KLA
NOW|ServiceNow
INTU|Intuit
PANW|Palo Alto Networks
PLTR|Palantir
SBUX|Starbucks
LOW|Lowe's
TJX|TJX Companies
BKNG|Booking Holdings
MDT|Medtronic
ISRG|Intuitive Surgical
GILD|Gilead Sciences
BMY|Bristol-Myers Squibb
DHR|Danaher
RTX|RTX
LMT|Lockheed Martin
BA|Boeing
DE|Deere
UPS|United Parcel Service
UNP|Union Pacific
COP|ConocoPhillips
SLB|SLB (Schlumberger)
NEE|NextEra Energy
SO|Southern Company
DUK|Duke Energy
CL|Colgate-Palmolive
MDLZ|Mondelez
MO|Altria
TGT|Target
F|Ford Motor
GM|General Motors
ANET|Arista Networks
CRWD|CrowdStrike
SHOP|Shopify
ADP|Automatic Data Processing
ELV|Elevance Health
CI|Cigna
REGN|Regeneron
VRTX|Vertex Pharmaceuticals
ZTS|Zoetis
PYPL|PayPal
EOG|EOG Resources
MMM|3M
FDX|FedEx
EMR|Emerson Electric
ETN|Eaton
PGR|Progressive
CB|Chubb"""

US_MID = """ETSY|Etsy
ROKU|Roku
DOCU|DocuSign
CHWY|Chewy
FIVE|Five Below
RH|RH
CROX|Crocs
PII|Polaris
THO|Thor Industries
HOG|Harley-Davidson
LEA|Lear
WWD|Woodward
GGG|Graco
ZION|Zions Bancorporation
CMA|Comerica
EWBC|East West Bancorp
WAL|Western Alliance Bancorporation
TXRH|Texas Roadhouse
CASY|Casey's General Stores
FIX|Comfort Systems USA
EME|EMCOR
OC|Owens Corning
RGLD|Royal Gold
JEF|Jefferies Financial
MANH|Manhattan Associates
CIEN|Ciena
LITE|Lumentum
ONTO|Onto Innovation
CELH|Celsius Holdings
FND|Floor & Decor
BJ|BJ's Wholesale Club
DT|Dynatrace
SNAP|Snap
PINS|Pinterest
DKNG|DraftKings
AFRM|Affirm
HOOD|Robinhood
COIN|Coinbase
RBLX|Roblox
U|Unity Software
DDOG|Datadog
NET|Cloudflare
MDB|MongoDB
TTD|The Trade Desk
ZS|Zscaler
OKTA|Okta
HUBS|HubSpot
TWLO|Twilio
SOFI|SoFi Technologies"""

US_SMALL = """PLUG|Plug Power
UPST|Upstart
RIOT|Riot Platforms
MARA|MARA Holdings
CLSK|CleanSpark
OPEN|Opendoor Technologies
LCID|Lucid Group
HIMS|Hims & Hers Health
RKLB|Rocket Lab
JOBY|Joby Aviation
ACHR|Archer Aviation
ASTS|AST SpaceMobile
IONQ|IonQ
RGTI|Rigetti Computing
SOUN|SoundHound AI
BBAI|BigBear.ai
FUBO|fuboTV
CHPT|ChargePoint
FSLR|First Solar
ENPH|Enphase Energy
RUN|Sunrun
SMCI|Super Micro Computer
APLD|Applied Digital
CVNA|Carvana
GME|GameStop
AMC|AMC Entertainment
NKLA|Nikola
BYND|Beyond Meat"""

# crypto: SYMBOL|Name|CoinGecko id|Binance pair|Yahoo fallback ticker (or -)
CRYPTO = {
    "Major": """BTC|Bitcoin|bitcoin|BTCUSDT|BTC-USD
ETH|Ethereum|ethereum|ETHUSDT|ETH-USD
BNB|BNB|binancecoin|BNBUSDT|BNB-USD
XRP|XRP|ripple|XRPUSDT|XRP-USD
SOL|Solana|solana|SOLUSDT|SOL-USD
DOGE|Dogecoin|dogecoin|DOGEUSDT|DOGE-USD
ADA|Cardano|cardano|ADAUSDT|ADA-USD
TRX|TRON|tron|TRXUSDT|TRX-USD""",
    "Large": """AVAX|Avalanche|avalanche-2|AVAXUSDT|AVAX-USD
LINK|Chainlink|chainlink|LINKUSDT|LINK-USD
DOT|Polkadot|polkadot|DOTUSDT|DOT-USD
LTC|Litecoin|litecoin|LTCUSDT|LTC-USD
BCH|Bitcoin Cash|bitcoin-cash|BCHUSDT|BCH-USD
XLM|Stellar|stellar|XLMUSDT|XLM-USD
ATOM|Cosmos|cosmos|ATOMUSDT|ATOM-USD
SHIB|Shiba Inu|shiba-inu|SHIBUSDT|SHIB-USD
TON|Toncoin|the-open-network|TONUSDT|-
SUI|Sui|sui|SUIUSDT|-
HBAR|Hedera|hedera-hashgraph|HBARUSDT|-
NEAR|NEAR Protocol|near|NEARUSDT|-
APT|Aptos|aptos|APTUSDT|-
UNI|Uniswap|uniswap|UNIUSDT|-
ETC|Ethereum Classic|ethereum-classic|ETCUSDT|-
FIL|Filecoin|filecoin|FILUSDT|-
AAVE|Aave|aave|AAVEUSDT|-
ARB|Arbitrum|arbitrum|ARBUSDT|-
OP|Optimism|optimism|OPUSDT|-
INJ|Injective|injective-protocol|INJUSDT|-
ICP|Internet Computer|internet-computer|ICPUSDT|-""",
    "Mid": """MKR|Maker|maker|MKRUSDT|-
RUNE|THORChain|thorchain|RUNEUSDT|-
STX|Stacks|blockstack|STXUSDT|-
IMX|Immutable|immutable-x|IMXUSDT|-
GRT|The Graph|the-graph|GRTUSDT|-
ALGO|Algorand|algorand|ALGOUSDT|-
EGLD|MultiversX|elrond-erd-2|EGLDUSDT|-
SAND|The Sandbox|the-sandbox|SANDUSDT|-
MANA|Decentraland|decentraland|MANAUSDT|-
AXS|Axie Infinity|axie-infinity|AXSUSDT|-
XTZ|Tezos|tezos|XTZUSDT|-
CRV|Curve DAO|curve-dao-token|CRVUSDT|-
LDO|Lido DAO|lido-dao|LDOUSDT|-
ENS|Ethereum Name Service|ethereum-name-service|ENSUSDT|-
GALA|Gala|gala|GALAUSDT|-
CHZ|Chiliz|chiliz|CHZUSDT|-
FLOW|Flow|flow|FLOWUSDT|-
ZEC|Zcash|zcash|ZECUSDT|-
DASH|Dash|dash|DASHUSDT|-
NEO|NEO|neo|NEOUSDT|-
VET|VeChain|vechain|VETUSDT|-
THETA|Theta Network|theta-token|THETAUSDT|-
QNT|Quant|quant-network|QNTUSDT|-
RENDER|Render|render-token|RENDERUSDT|-
FET|Fetch.ai|fetch-ai|FETUSDT|-
TIA|Celestia|celestia|TIAUSDT|-
SEI|Sei|sei-network|SEIUSDT|-""",
    "Small & meme": """PEPE|Pepe|pepe|PEPEUSDT|-
BONK|Bonk|bonk|BONKUSDT|-
WIF|dogwifhat|dogwifcoin|WIFUSDT|-
FLOKI|Floki|floki|FLOKIUSDT|-
JASMY|JasmyCoin|jasmycoin|JASMYUSDT|-
JUP|Jupiter (Solana)|jupiter-exchange-solana|JUPUSDT|-
PYTH|Pyth Network|pyth-network|PYTHUSDT|-
RAY|Raydium (Solana)|raydium|RAYUSDT|-
JTO|Jito (Solana)|jito-governance-token|JTOUSDT|-""",
}

# ETFs: SYMBOL|Name|category|Yahoo-compatible?  (India ETFs end in .NS)
ETFS_IN = """NIFTYBEES.NS|Nippon India Nifty 50 BeES|Broad index
JUNIORBEES.NS|Nippon India Nifty Next 50 Junior BeES|Broad index
MID150BEES.NS|Nippon India Nifty Midcap 150 ETF|Broad index
BANKBEES.NS|Nippon India Nifty Bank BeES|Sector & theme
ITBEES.NS|Nippon India Nifty IT ETF|Sector & theme
PHARMABEES.NS|Nippon India Nifty Pharma ETF|Sector & theme
PSUBNKBEES.NS|Nippon India Nifty PSU Bank BeES|Sector & theme
CPSEETF.NS|CPSE ETF|Sector & theme
GOLDBEES.NS|Nippon India Gold BeES|Gold & silver
SILVERBEES.NS|Nippon India Silver ETF|Gold & silver
LIQUIDBEES.NS|Nippon India Liquid BeES|Bonds & cash
MAFANG.NS|Mirae Asset NYSE FANG+ ETF|International
MASPTOP50.NS|Mirae Asset S&P 500 Top 50 ETF|International"""
ETFS_IN_ISIN = [("MON100.NS", "Motilal Oswal Nasdaq 100 ETF", "International", "INF247L01AP3"),
                ("MAHKTECH.NS", "Mirae Asset Hang Seng TECH ETF", "International", "INF769K01HS7"),
                ("HNGSNGBEES.NS", "Nippon India Hang Seng BeES", "International", "INF204KB19I1")]
ETFS_US = """SPY|SPDR S&P 500 ETF|Broad index
VOO|Vanguard S&P 500 ETF|Broad index
VTI|Vanguard Total Stock Market ETF|Broad index
QQQ|Invesco QQQ (Nasdaq 100)|Broad index
DIA|SPDR Dow Jones Industrial Average ETF|Broad index
IWM|iShares Russell 2000 ETF|Broad index
XLK|Technology Select Sector SPDR|Sector & theme
XLF|Financial Select Sector SPDR|Sector & theme
XLE|Energy Select Sector SPDR|Sector & theme
XLV|Health Care Select Sector SPDR|Sector & theme
XLY|Consumer Discretionary Select Sector SPDR|Sector & theme
XLP|Consumer Staples Select Sector SPDR|Sector & theme
XLI|Industrial Select Sector SPDR|Sector & theme
XLU|Utilities Select Sector SPDR|Sector & theme
XLB|Materials Select Sector SPDR|Sector & theme
XLRE|Real Estate Select Sector SPDR|Sector & theme
XLC|Communication Services Select Sector SPDR|Sector & theme
SMH|VanEck Semiconductor ETF|Sector & theme
ARKK|ARK Innovation ETF|Sector & theme
URA|Global X Uranium ETF|Sector & theme
ICLN|iShares Global Clean Energy ETF|Sector & theme
VNQ|Vanguard Real Estate ETF|Sector & theme
EEM|iShares MSCI Emerging Markets ETF|International
VWO|Vanguard FTSE Emerging Markets ETF|International
EFA|iShares MSCI EAFE ETF|International
VGK|Vanguard FTSE Europe ETF|International
EWJ|iShares MSCI Japan ETF|International
EWZ|iShares MSCI Brazil ETF|International
FXI|iShares China Large-Cap ETF|International
KWEB|KraneShares China Internet ETF|International
INDA|iShares MSCI India ETF|International
GLD|SPDR Gold Shares|Gold & silver
SLV|iShares Silver Trust|Gold & silver
TLT|iShares 20+ Year Treasury Bond ETF|Bonds & cash
IEF|iShares 7-10 Year Treasury Bond ETF|Bonds & cash
HYG|iShares High Yield Corporate Bond ETF|Bonds & cash
LQD|iShares Investment Grade Corporate Bond ETF|Bonds & cash
USO|United States Oil Fund|Sector & theme
UNG|United States Natural Gas Fund|Sector & theme"""

# indices: SYMBOL|Name|region|stooq code or -
INDICES = """^NSEI|Nifty 50|India|-
^BSESN|Sensex|India|-
^NSEBANK|Nifty Bank|India|-
^CNXIT|Nifty IT|India|-
^CNXAUTO|Nifty Auto|India|-
^CNXPHARMA|Nifty Pharma|India|-
^CNXFMCG|Nifty FMCG|India|-
^CNXMETAL|Nifty Metal|India|-
^CNXENERGY|Nifty Energy|India|-
^CNXREALTY|Nifty Realty|India|-
^NSMIDCP|Nifty Next 50|India|-
^INDIAVIX|India VIX|Volatility|-
^GSPC|S&P 500|US|^spx
^NDX|Nasdaq 100|US|^ndx
^DJI|Dow Jones Industrial Average|US|^dji
^IXIC|Nasdaq Composite|US|-
^RUT|Russell 2000|US|-
^VIX|VIX (US fear index)|Volatility|-
^FTSE|FTSE 100|Europe|^ukx
^GDAXI|DAX|Europe|^dax
^FCHI|CAC 40|Europe|-
^STOXX50E|Euro Stoxx 50|Europe|-
^N225|Nikkei 225|Asia-Pacific|^nkx
^HSI|Hang Seng|Asia-Pacific|^hsi
000001.SS|Shanghai Composite|Asia-Pacific|-
^KS11|KOSPI|Asia-Pacific|-
^AXJO|ASX 200|Asia-Pacific|-"""

COMMODITIES = """GC=F|Gold (futures)|Metals
SI=F|Silver (futures)|Metals
HG=F|Copper (futures)|Metals
PL=F|Platinum (futures)|Metals
CL=F|WTI crude oil (futures)|Energy
BZ=F|Brent crude oil (futures)|Energy
NG=F|Natural gas (futures)|Energy"""

CURRENCIES = """INR=X|USD/INR|Major pairs
EURUSD=X|EUR/USD|Major pairs
GBPUSD=X|GBP/USD|Major pairs
JPY=X|USD/JPY|Major pairs
EURINR=X|EUR/INR|Major pairs
DX-Y.NYB|US Dollar Index (DXY)|Major pairs"""


def rows(block, n):
    out = []
    for line in block.strip().splitlines():
        p = [x.strip() for x in line.split("|")]
        if len(p) != n:
            raise ValueError("bad universe line: %r" % line)
        out.append(p)
    return out
