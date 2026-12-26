# Dip Radar (Tier 1 + research + paper signals)

Scans indices, India + US large-cap stocks, ETFs, 15 crypto, commodities and currencies. Shows a Dip score and a
Quality score for every asset, flags dumps, and gives a template "research view". No server to pay for.

## Set up (about 15 minutes, all from a browser)
1. Create a free GitHub account, then a **public** repository named `dip-radar`.
   (Public means the results file is readable by anyone. It holds no secrets, only prices and scores.)
2. Upload every file in this folder to the repo, keeping the folders (`docs/`, `.github/workflows/`).
   Easiest on a computer: "Add file > Upload files". The zip contains the exact layout.
3. Settings > Pages > Source: "Deploy from a branch", branch `main`, folder `/docs`. Save.
4. Settings > Actions > General > Workflow permissions: choose "Read and write permissions". Save.
5. Actions tab > "Dip Radar scan" > Run workflow. Wait a few minutes. It tests, scans, and saves `docs/latest.json`.
6. Open `https://YOUR-USERNAME.github.io/dip-radar/` to see the pages.
7. On iPhone: install Scriptable, paste `widget.js`, set `USER` and `REPO` at the top, add a Medium Scriptable widget.
   Tapping it opens the page.

The scan then runs about every 3 hours (GitHub may delay it).

## What the scores mean
- **Dip score 0-100:** how unusual the fall is for that asset (7, 30, 90-day drops and distance from the 52-week high,
  each measured against the asset's own normal volatility).
- **Quality score 0-100:** PRICE-BASED in this version: long-term trend, prior-year growth, trend direction, depth of fall,
  liquidity. It does not see company fundamentals. Indian ETFs trading more than 3% above NAV lose 20 points.
- **Verdicts:** Strong candidate / Watch / Avoid / Possible data error / No dip. All mean "worth researching", never "buy".

## Known limits (be aware)
- Not tested against the live internet before delivery. Unit tests and a fake-data run pass. Read the "errors" list on the
  Settings tab after the first run; a bad ticker (for example after a company demerger) is skipped and listed there.
- Yahoo Finance's feed is unofficial and may rate-limit or block GitHub servers. Retry the workflow if so.
- Second-source price checks cover US stocks/ETFs, major indices (Stooq) and crypto (CoinGecko). India stocks, commodities
  and currencies are "single source".
- Cause of a dip is not checked against news, and social/X and research tabs are placeholders for the next phase.
- Backtest uses today's constituents (survivorship bias), ignores taxes and does not use the market-wide/specific split.
- Change stocks or thresholds in `config.json`. `make_config.py` regenerates the default list.

## New in this version
- **Research tab:** for each dumped asset, why it is dumping (themes from headlines with source links), pros, cons,
  red flags, and where sources disagree. Sources are tiered: Top-rated outlet / Specialist or independent / Unrated.
  The tier lists are in `config.json` (research > tiers): edit them to add outlets you trust.
- **Social tab:** StockTwits, Reddit, Hacker News (and X if you add a token). Shows mood, spam warnings and the posts.
  Reddit and StockTwits often block cloud servers: the channel status says so instead of hiding it.
- **AI Signals tab:** BUY / WATCH / NO TRADE with entry limit, stop, two targets, risk/reward and position size.
  Most days there will be NO BUY signal. That is intended.
- **Track Record tab:** permanent ledger (`docs/ledger.jsonl`, hash-chained, append-only), win rate, profit factor,
  expectancy, drawdown, benchmark comparison, confidence calibration, post-trade reviews, weekly/monthly reports.
- **Manage signal workflow:** Actions > "Manage signal" lets you close a signal or amend a level by hand. The original
  levels stay on record forever.

## Optional paid/keyed features (off by default)
- X (Twitter): add secret `X_BEARER_TOKEN` and set `research.channels.x` to true in config.json. X's API is paid.
- LLM summary of headlines: add secret `ANTHROPIC_API_KEY` and set `research.llm_enabled` to true. Costs money per run,
  only the top dumped assets are summarised, and the output is labelled unverified.
  (Settings > Secrets and variables > Actions > New repository secret.)

## Honest limits of the signal engine
- "AI" here is a documented rule engine (rules-v1). It does NOT yet use fundamentals/valuation data, investor-strategy
  research or crash analogues beyond this asset universe. Confidence is not a probability of profit; see the calibration table.
- Daily bars only. If a stop and a target fall in the same day, the result is marked AMBIGUOUS and counted at the stop.
  Stops/targets use completed days only, so levels react with up to a day's delay.
- Paper trading only. Slippage 0.1% each way and 0.2% round-trip cost are assumed (config). Taxes are not modelled.
- The ledger is tamper-EVIDENT (a hash chain), not tamper-proof; the repo owner can still rewrite Git history.
- Signal history starts on the first run. No past signals are invented; the Backtest tab is a separate simulation.

## Asset universe and tiers (new)
- 600+ assets: Indian and US stocks split into Blue chip, Large cap, Mid cap and Small cap; crypto split into Major, Large, Mid and Small & meme;
  ETFs by category; indices by region; commodities; currencies. Defined in `universe.py`; run `python make_config.py` to regenerate `config.json`.
- Tiers are my classification by usual rank bands, not live market-cap data, and will be wrong for some names. Edit `universe.py` to fix them.
- A wrong or renamed ticker is skipped and listed under Settings > Last scan problems.
- Crypto prices now come from Binance's public data host as USDT pairs (labelled USDT, never USD). Yahoo is used only as a labelled fallback.
- The scan runs every 6 hours with a small worker pool, a 25-minute fetch budget and one retry pass.
- Optional secret `STOOQ_API_KEY` turns on the US second-source price check. Without it US prices are single-source (shown on each card).

## Sources, About and AI summaries (new)
- **More sources:** targeted searches for named publishers (Bloomberg, Reuters, Barron's, CNBC, Motley Fool, TipRanks, 24/7 Wall St., Simply Wall St., Seeking Alpha,
  and Indian and crypto outlets), plus **SEC EDGAR filings** for US stocks. The company's earnings press release is read in full from the SEC filing.
- **News articles:** headlines and short publisher snippets only, with a link to the original. Full-article copying is not done (terms and paywalls).
- **Summary tab:** snapshot, key statistics, a fuller "why it fell" with a dated timeline, and Pros, Cons and Risks that show the top 3 and expand to more.
- **About:** Wikipedia text (CC BY-SA, attributed) plus SEC facts for US companies. Cached in `docs/about.json`.
- **AI summaries (optional, off until you add a key):** add the secret `GEMINI_API_KEY` (free tier from Google AI Studio) and the scan summarises the sources for up to 12 assets per run.
  Every AI point must cite a source or it is dropped, and it is labelled "unverified". Free-tier prompts may be used by Google to improve its products, so only public text is sent.
  Without a key the app uses its rule-based summary and says so. Results are cached in `docs/ai_cache.json` to save quota.
- **Secret `SEC_USER_AGENT`:** set it to your name and email, for example `Your Name you@example.com`. SEC and Wikipedia require a contact in the User-Agent.
- **Not available for free:** market cap, P/E, dividend yield and analyst-rating percentages. They come from paid licences, so the app does not show them.

## Simple Mode and Pro Mode (new)
- One app, two interfaces on the same data. Switch with the **Simple / Pro** control at the top; your choice is remembered on this device.
- **Simple Mode:** market mood and main indices, top dips, "worth watching" ideas (starting to bounce, near their worst point this year, notable declines), your
  watchlist, and a plain asset page (price, today/week/month, one chart, how far it has fallen, what is happening, positives and concerns, headlines).
- **Pro Mode:** the full research terminal (Markets, Research, Signals, Record, More). More Pro tabs (technical indicators, scenarios, fundamentals, historical dips) come next.
- **Watchlist:** tap the star on any asset. It is stored in your browser on this device only (no account, no sync) and survives switching modes.
- The iPhone widget ranks by Dip Score only, never by AI or buy signals.
