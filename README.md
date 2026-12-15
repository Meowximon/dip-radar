# Dip Radar (Tier 1)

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
