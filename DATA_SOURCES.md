# Dip Radar: data source comparison

Checked on 20 Dec 2026 against provider documentation and public sources. **Free is not the same as permanent or unlimited.**
Limits and terms change, so re-check before relying on any row. Items marked **UNVERIFIED** were not confirmed.
"Probe" means the result must be confirmed by running `probe.py` from GitHub's servers, because many providers block cloud IPs.

Not legal advice. Dip Radar's repository and web page are public. Several providers allow personal use only, so
publishing their raw data on a public page may break their terms. See "Licensing risk" at the end.

## Probe results (20 Dec 2026, run from a GitHub-hosted runner)

Works: Yahoo (chart endpoint), BSE bhavcopy (returned data), AMFI NAV file (about 5 s), Binance Vision static files, data-api.binance.vision REST,
CoinGecko keyless (one call), DexScreener, GeckoTerminal, Frankfurter v1 and v2.
Blocked (HTTP 403 Access Denied): NSE archives bhavcopy (0 of 5 dates), NSE all-index closes, niftyindices.com historical.
Blocked (HTTP 451): api.binance.com, as expected for US-hosted servers.
Stooq without a key: no reply after about 50 seconds, so it is unusable keyless (a free key is untested).
Not tested yet (no keys added): Stooq with key, CoinGecko Demo, FRED.
Consequence: NSE data cannot be fetched from GitHub. Yahoo remains the primary source for Indian stocks and indices for now; BSE bhavcopy is the
only verified official Indian exchange file and is a candidate second source (matched by ISIN, shown as BSE prices).

## Summary table

| Provider | Key? | Free limits (verified) | History | Terms / licence | Use in Dip Radar |
|---|---|---|---|---|---|
| Yahoo Finance (current) | No | Undocumented, unofficial | 10y daily | Personal use only; no commercial use; can change or stop any time | Fallback only; plan to stop depending on it |
| Stooq | **Yes** (free, CAPTCHA) | Daily request quota (number not published) | 30y+ daily; hourly ~9 months | Free for non-commercial use | US stocks/ETFs, global indices, FX, metals. Probe |
| NSE archives (bhavcopy) | No | Anti-bot protection; HTTP 403 if too fast | From 1990s | Public files; vendor feeds need NSE agreement; commercial use needs NSE licence (forum statement, **UNVERIFIED officially**) | Indian stocks/ETFs: official daily OHLCV. Probe |
| NSE `ind_close_all` | No | Same as above | Daily files | Same as above | Nifty 50 / Next 50 / Midcap, India VIX. Probe |
| niftyindices.com | No | No official API; Cloudflare protection | From 1999 | Scraping only | Backup for index history. Probe |
| BSE bhavcopy | No | **UNVERIFIED** | **UNVERIFIED** | **UNVERIFIED** | Backup for Indian stocks. Probe |
| AMFI NAV file | No | One public file | Latest; history report **UNVERIFIED** | Public; **terms UNVERIFIED** | Official ETF NAV (already used) |
| Binance Vision (data.binance.vision) | No | Static files, no stated rate limit | Since listing, daily and monthly zips | Dataset terms file exists (read before public use); scripts MIT | Majors: daily OHLCV, spot USDT pairs. Probe |
| Binance REST (api.binance.com) | No | Returns HTTP 451 to US IPs; GitHub runners are US-hosted | Recent klines | Binance eligibility terms | Not usable from GitHub |
| CoinGecko Demo | **Yes** (free) | 10,000 calls/month; 30 to 100 calls/min (sources conflict) | 1 year daily | Attribution required; no commercial licence | Market cap and volume snapshots only |
| CoinGecko keyless | No | About 5 to 30 calls/min shared by IP | Limited | Attribution required; not for scheduled polling | Do not use |
| CoinMarketCap Basic | **Yes** (free) | 15,000 credits/month, 50 calls/min | 1 year daily | Sources conflict on commercial rights | Optional market cap cross-check |
| DexScreener | No | About 300/min (pairs, tokens), 60/min (others) | **None** (current snapshot only) | No competing products; support as-is; may limit any time | DEX pairs, liquidity, volume. We build history ourselves |
| GeckoTerminal | No | 10 to 30 calls/min | Pool OHLCV candles | Free; attribution appreciated or required | Memecoin/Solana pool OHLCV. Probe |
| Birdeye | **Yes** | About 30K compute units/month (about 375 OHLCV calls) | Yes | Third-party summary only | Not recommended |
| Jupiter | Key or keyless | Free key 1 request/s; keyless 0.5 request/s | Prices | **Endpoint UNVERIFIED** | Optional Solana price cross-check |
| Frankfurter | No | Soft fair-use limits | Daily from 1999 (ECB) | Free, commercial OK for blended rates | USD/INR, EUR/USD, GBP/USD, USD/JPY etc. Daily reference rates only |
| FRED | **Yes** (free) | About 120 requests/min per key | Long | Many series are third-party copyrighted: personal use unless permission | WTI, Brent, gas, VIX, rates. Personal use |
| Alpha Vantage | **Yes** (free) | **25 requests/day**, 5/min; free daily history limited to recent 100 points | Short on free | Free key terms | Tiny cross-check only, or skip |
| TejHQ | **UNVERIFIED** | Could not confirm a free India data offering | | | Not used. Please tell me what you meant |

## By asset category

**Indian stocks and ETFs.** Primary: NSE bhavcopy files (official, daily OHLCV and volume). Fallback: BSE bhavcopy. Last resort: Yahoo.
Risk: NSE actively limits automated access, so GitHub's servers may be blocked. This is the biggest unknown. Probe.

**US stocks and ETFs.** Primary: Stooq with a free key. Fallback: Yahoo. Alpha Vantage cannot cover 47+ symbols on 25 requests/day.

**Indices.** India: NSE `ind_close_all` and niftyindices.com. US and global: Stooq. VIX: FRED `VIXCLS` (personal use) or Stooq.
S&P and Nasdaq series on FRED are copyrighted by third parties.

**Commodities.** WTI, Brent, natural gas: FRED daily EIA series (to be confirmed by probe). Copper: monthly only on FRED.
Gold and silver spot: **no confirmed free, licensed source.** Options: Stooq spot (non-commercial), futures via Stooq or Yahoo,
or gold ETFs (GOLDBEES from NSE) as a clearly labelled proxy. Spot, futures and ETF prices must never be mixed.

**Crypto.** Majors: Binance Vision daily files (USDT pairs, label them USDT, never as USD). Market cap: CoinGecko Demo (one call per scan).
Solana and memecoins: DexScreener snapshots every scan plus GeckoTerminal pool candles; own history grows over time.

**Forex.** Frankfurter (ECB reference rates, daily, not live). DXY has no confirmed free source: an approximate synthetic index can be computed
from ECB rates and must be labelled as an estimate.

**ETF premium/discount.** NAV: AMFI (official, daily, lagged for overseas ETFs). Price: NSE bhavcopy close. iNAV: published by fund houses; free machine-readable
access is **UNVERIFIED**. Premium % = (price - NAV) / NAV x 100, only when both are for the same date, and the dates are shown.

## GitHub limits that matter

- GitHub-hosted runners are free for public repositories.
- Scheduled workflows in a public repository are disabled automatically after 60 days with no repository activity, so a keep-alive is needed.
- Exact repository size limits were not verified. Design for a small repository: append-only CSV files per asset per year, squashable data branch.

## Licensing risk

Yahoo, Stooq, FRED (copyrighted series), CoinGecko Demo and NSE terms limit use to personal or non-commercial purposes or require attribution.
Dip Radar's page is public, so showing their raw prices publicly may breach those terms. Safer options, in order: keep the app personal (do not promote it),
show derived scores and percentages instead of raw redistributed series, add the required attributions, or get written permission. If Dip Radar becomes
a business, these sources would need commercial licences, which would end the zero-cost plan.

## News, filings, About and AI sources (added 20 Dec 2026)

Robinhood's stock pages show news from partner publishers (its own page lists Bloomberg via Google News, The Motley Fool, 24/7 Wall St., TipRanks,
Simply Wall St. and Seeking Alpha; older announcements also name Reuters, Barron's and the Wall Street Journal). That feed is licensed, so Dip Radar does
not copy it. It reaches the same publishers by public routes:

| Source | Used for | Terms / limits (checked) | Status |
|---|---|---|---|
| Google News RSS, publisher-restricted queries | Headlines and dates from named publishers (Bloomberg, Reuters, Barron's, CNBC, Motley Fool, TipRanks, 24/7 Wall St., Simply Wall St., Economic Times, Moneycontrol, CoinDesk ...) | RSS feed; links go through Google | Probe |
| Seeking Alpha per-symbol RSS | Headlines for US stocks/ETFs | Seeking Alpha's feeds are limited to personal, non-commercial use | Probe; may be blocked |
| SEC EDGAR (data.sec.gov) | Official filings: 8-K items, earnings releases (Exhibit 99.1 read in full) | Free, public; declared User-Agent required; max 10 requests/second | Probe |
| Wikipedia REST API | "About" text | CC BY-SA, attribution required; descriptive User-Agent required | Probe |
| Gemini API free tier (optional) | AI summary of public snippets and filing text | Free tier exists, limits vary and are not guaranteed; free-tier prompts may be used to improve Google's products and read by reviewers, so only public text is sent | Optional; probe with key |
| Anthropic API (optional) | Same, if you choose to add that key | Paid | Optional |

Not used on purpose: Robinhood's own pages and feeds (licensed content), full-text copying of news articles (most publishers' terms restrict it and Bloomberg, WSJ and
Barron's are paywalled), and paid data for market cap, P/E, dividend yield and analyst ratings. Only headlines, short publisher snippets and links are stored; the
original article is one tap away.
