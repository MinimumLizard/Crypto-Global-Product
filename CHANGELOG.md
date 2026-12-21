# Changelog

## 2026-12-19 — Charts for every coin, events, breadth and US macro (decision 0029)

- **Chart library for every listed coin:** daily lines for the most traded coins, Sunday lines for every other coin
  that has been listed (migration 0011, `listed_since`). Coin pages say which; chart pages use a drop-down past 12 coins.
- **Coin event feed** (new model `crypto_events`, free; collector `us_regulators`): new highs, unusually large days,
  deep falls, listings and Bitstamp's own changes, halvings, and SEC press releases about crypto-assets tagged with the
  coins they name. On coin pages, the markets page, the weekly e-mail and `/api/v1/crypto/events`.
- **Across the market** (new model `crypto_breadth`, Charts plan, a week late for free): market breadth, an
  equal-weighted index per sector, and a weekly correlation table of the 20 most traded coins. Three new chart pages,
  an e-mail section and `/api/v1/crypto/breadth`.
- **US macro** (new model `us_macro`, Charts plan, a week late for free; four collectors): net liquidity from the Fed's
  H.4.1 and the Treasury's cash account, Treasury yields and the curve, CPI and unemployment from the BLS. Three chart
  pages (net liquidity, rates and the yield curve, inflation and jobs), an e-mail section and `/api/v1/macro`.
- Migrations 0011 to 0014; new schema `macro`; tier-leak markers and tests for every new model and collector.

## 2026-12-19 — The whole market, not ten coins (decision 0028)

- **Every coin Bitstamp prices in dollars** is now collected, discovered from Bitstamp's own list each day, instead of
  ten typed-in coins. New listings arrive with their whole history; delistings are a note, not a failure. The ten core
  coins and ETH/BTC must stay listed.
- **Coin register** (`config/crypto_assets.yaml`): names, 13 sectors and kinds for about 200 coins, exported to the
  website. Unknown coins still show, under their ticker.
- **Which coins are listed** (new model `crypto_universe`, free): a month of history, trades on 20 of 30 days, a
  median day of US$10,000; ranked by trading. Deep coverage for the chart library: the ten core coins plus any coin in
  the top 25 on a month-end, never removed. `crypto_charts` and `crypto_cycle` follow it.
- **Markets page**: listed coins most traded first, with sector column and filter (also `?sector=`), sector boxes by
  their middle coin, the day's breadth, a "traded too thinly" list with reasons, stablecoins and gold tokens with
  their distance from the peg. Movers, ticker, front page, search, portfolio, chart pickers and the weekly e-mail all
  follow the data. Prices under a cent show four significant figures.
- **Coin pages**: sector, rank by trading, typical day's trading, listing status, and a note when the chart library
  does not cover the coin yet.
- **The whole market by size** (new model `crypto_marketcap`, page `/crypto/whole-market`): CoinMarketCap's 1,000
  largest coins, totals, shares and sectors by size. Built and tested; switched off until the owners add the free key
  and CoinMarketCap confirms the terms.
- New API routes `/api/v1/crypto/universe` and `/api/v1/crypto/market-caps`; tier-leak markers for both models.

## 2026-11-26 — Preview for the walk-through with Janu; Bitstamp without a licence request

- The private preview was refreshed: prices to 25 November 2026; the Bitcoin network data stays at 19 November.
- Decision 0027: use Bitstamp's data without asking for a licence, and switch sources only if there are issues. The
  public-launch blocker stays until the owners say "go public".

## 2026-11-25 — A markets terminal with personal tools

- **Markets** reads like a research terminal:
  - the biggest rises and falls today and this week;
  - one table of every coin priced in dollars, sortable by any column, with search, stars and "my watchlist only";
  - 90-day sparklines;
  - ETH/BTC linked below the table.
- **Coin pages**:
  - a large price with 1-day, 7-day, 30-day and 1-year changes;
  - key figures: highest and lowest close and their dates, days since the high, fall from it, volatility;
  - 52-week and all-time range bars;
  - every chart in the library for that coin.
- **My coins** (`/portfolio`, new in the menu):
  - a watchlist;
  - a portfolio tracker (amounts, optional price paid, value, share, change since paid).
  - Everything stays in the visitor's browser; nothing is sent to us. It is a calculator, not advice.
- **Search** in the header (coins, charts, lessons, main pages). The front page offers "continue where you left off"
  after a visitor has chosen a starting point.
- How it works:
  - All of the above is one small plain script (`web/public/terminal.js`). It only sorts, filters, shows, hides and
    adds up; every link and figure is rendered by the server.
  - Its listeners sit on the document, so React's own page code cannot break them.
  - Static preview copies keep it inline.
- Decision 0026:
  - this terminal;
  - the price history for a public launch: Bitstamp for private previews; send the Bitstamp letter now;
  - the labelled Kaggle copy of Bitstamp's history (CC BY-SA, credited), but only if there is neither a licence nor
    revenue by launch, and taken down if anyone objects;
  - never Yahoo-derived data or Mt. Gox's records.
- Checks: Python 133 passed + 2 skipped, web unit 80, type check, build, tier-leak 36 (now including `/portfolio`),
  copy lint clean.

## 2026-11-08 — Janu's feedback: start from where the visitor is

- The front page opens with **"Where are you starting from?"** (new to crypto; knows a bit but hasn't started; owns
  some but confused; invests and wants deeper analysis). Each leads to `/start/…`: two sourced statistics so
  people feel seen (FCA, ASX, OECD, National Anti-Scam Centre; source beside each), **one** question about what they
  want to understand first, and **three** next steps. Questions are about knowledge only, never money or goals
  (that would be personal advice: hard rule 3). "Start here" joins the menu.
- **"Was this lesson useful?"** after every lesson, and the real count once 25 different people have said yes
  (migration 0008: the website reads one number, never the votes).
- Decision 0025 records the chart library, the free network data and Janu's feedback, including what waits: a free
  week of Research for a review (needs accounts; disclosure rules), a chatbot (cost, lawyer), e-mail capture, and
  care over Sri Lanka (the central bank's 2023 warning against promoting crypto).
- Checks: Python 133 passed + 2 skipped, web unit 76, type check, build, tier-leak 36, copy lint clean.

## 2026-11-01 — The chart library, the Bitcoin network, the basics course, a live preview

- **Chart library** (`/charts`): 30 live charts and 21 planned, by topic, each tagged with the data it needs and
  whether that data is free, needs a licence or is paid (`docs/charts.md`). Each chart page: the chart for any coin,
  latest readings, what it shows, how it is calculated, how to read it and its limits, where its data comes from.
- **New model `crypto_charts`** (Charts tier; migration 0006, long-form series): 350-day and two-year averages, two-
  and four-year running returns, year to date and quarterly returns, RSI (daily and weekly), MACD, Bollinger bands,
  one-year volatility, Sharpe and Sortino ratios, and price, correlation and beta against bitcoin. Tested against
  hand calculations; 452,316 rows on Bitstamp's history in about 10 seconds; on new days every model only added
  rows (no published row changed).
- **The Bitcoin network, free**: a collector that speaks Bitcoin's peer-to-peer protocol, verifies every block
  header (proof of work, links, difficulty rules), stores blocks six deep after a second peer agrees (migration
  0007, append-only), and the `btc_network` model: supply, issuance, inflation, stock-to-flow, difficulty, hash
  rate and ribbons, halving countdown, Puell multiple. A day is published only once Bitcoin's median-time rule
  fixes it.
- **Crypto basics**: a free ten-lesson course for first-time users (`/learn/basics/…`), now the front page's path.
- **Live preview on GitHub Pages**, every page encrypted with the owners' password (decision 0024); waits for the
  owners to turn on Pages and set `PREVIEW_PASSWORD`.
- **Data research** (`docs/charts.md`, `config/sources.yaml`): no free source allows commercial display of a long
  price history (cheapest: CoinMarketCap Startup, US$79/month); CoinMarketCap's free plan allows one year; the
  Bitcoin network, US agencies' macro data and Open Bitcoin Metrics (CC BY 4.0) are free.
- E-mail: the locked sections now name the Charts and Research plans; the weekly e-mail gains chart-library and
  network sections. Checks: Python suite, web unit 74, type check, build, tier-leak 36, copy lint clean.

## 2026-10-21 (evening) — Phases 0 and 1 approved; blue and white for everyday investors; a free way to launch

- **Phases 0 and 1 approved** (decision 0023). The terminal look was too technical for retail investors: the site
  is now white and blue with serif headings (Source Serif 4, open font licence), plain sentences first, "What this
  means" notes, simpler tables, a numbered path of six lessons (the Learn page follows the same order), the coming
  rebalancing lab and "How we work". The private preview was republished (same link).
- **No advance request to Whop**; the site stays plainly educational. Plan 12.1: how two people share one Whop
  business (both Owners; the first linked payout account owns the revenue in Whop's records), payouts to Australia or
  Sri Lanka, identity checks.
- **The rebalancing lab** (educational version) moves into Phase 2; public only after the lawyer's view.
- **Hosting:** GitHub Pages and Vercel's free plan forbid commercial sites; Cloudflare Pages' free plan does not.
  `export-static.mjs --public` copies what an anonymous visitor sees as plain files (own fonts and chart library);
  `.github/workflows/publish-site.yml` publishes it daily to Cloudflare Pages once enabled, and refuses while any
  enabled data source still needs permission.
- **Data without cost** (plan 12.6): CoinMarketCap's free Basic API plan allows commercial display (one year of
  history); it is recorded in `config/sources.yaml`. Every other free source checked forbids it or is unclear. The
  Bitstamp and CoinMarketCap letters now ask about a small-business rate and about keeping our own daily record.
- Checks: Python tests pass, web unit 58, type check, build, tier-leak 28, copy lint clean.

## 2026-10-21 (later) — A terminal look, the MiniLizard map, the phases revised

- **The site redesigned** after the owners said it looked "too AI-generated": dark by default (a light theme follows
  the visitor's setting), IBM Plex Sans with Plex Mono for every number, a brass accent, square panels with a heading
  row and a date chip, a ticker strip of every tracked asset's latest close under the header, today's UTC date, and
  the current section marked in the navigation. The front page is now a "today" screen: a briefing written from the
  day's closes (facts only), every asset in one table with 90-day trend lines, bitcoin's history, and bitcoin's long
  averages (Charts tier; free visitors see them a week late). Manrope removed; Plex is under the SIL Open Font
  Licence (`web/app/fonts/IBM-Plex-OFL.txt`). Chart colours no longer repeat the accent as the second series.
- The front page now shows `crypto_cycle`, so the tier-leak suite checks `/` for it too (`web/lib/routes.ts`).
- **`docs/minilizard-gap.md`**: every part of the old MiniLizard terminal mapped to what comes back, reframed, cannot
  come back (and which hard rule stops it), or needs paid data (with prices); three versions of portfolio rebalancing
  and their legal weight.
- **Plan §9 revised**: Phase 1 foundations (accounts through Whop, staging behind a password, notes, e-mail),
  Phase 2 the terminal's licensed parts, launch gate, Phase 3 paid-data sections, Phase 4 the rebalancing lab.
  Plan §12.1 records where the owners live and how Whop enforces its rules.
- The private preview republished with the new look (same link). Checks: Python 114 passed + 2 skipped, web unit 58,
  type check, build, tier-leak 28, copy lint clean.

## 2026-10-21 — The owners' first answers

- **Name: Cointrigue**; tier names (Free, Charts, Research, Research + Calls) and prices approved and shown on the plans
  page; crypto first (decision 0022). `cointrigue.com` is registered by someone else; other endings are free.
- **Plan §12:** starting without a company and selling through Whop (fees, Whop's approval for crypto education,
  liability and tax); licensed price data without Bitstamp (CoinMarketCap Startup, CoinGecko Analyst); the name; how
  to get a real live site.
- **A private clickable preview** of the site on real Bitstamp prices to the 2026-10-20 close (36 pages, Free and
  Research views), published for the owners only. The export banner's tier switch now says "Research".
- Bitstamp history refreshed in the development database (+22 candles); the models added only new rows and changed
  no earlier ones. Checks: web unit 58, type check, build, tier-leak 28, copy lint clean.

## 2026-10-19 — Phase 0 (awaiting approval)

- **Safety copy of the old Crypto terminal**: `scripts/backup_repos.sh` (adapted from the shared platform's, narrowed
  to Crypto) made a verified bundle of every branch (74 commits) and fingerprints of all 703 files; the bundle was
  restored and every `data` file re-checked. Kept outside git.
- **Platform ported from TBD@ca7e44c** (decision 0020): core, model framework and registry, jobs, compliance tools,
  the Bitstamp collector, `crypto_market`, `crypto_cycle`, `crypto_trend_bands`, the website shell, the tier-leak
  suite, the static-preview exporter, CI and workflows. Everything Sri Lankan left out.
- **Fresh migrations** 0001–0005 with row-level security on every table; the test finds every schema itself.
- **Dates are UTC days**; generic tests now use synthetic models and scratch tables; the recent-window tier rule stays
  tested; a calendar without a publication hour fails loudly.
- **A crypto weekly e-mail** on the shared layout and tier rule, covered by the tier-leak suite (no delayed preview in
  an e-mail); a crypto home page; a neutral placeholder name and mark.
- **Copy lint** now also bans the compared paid service's names and entry/exit framing.
- **Checks:** Python 116 passed (114 + 2 cross-check tests on the full Bitstamp history), web unit 58, type check,
  build, tier-leak 28, copy lint clean; CI green. The 30 public cross-checks re-run on Bitstamp's history to
  2026-10-18: 0 failed.
- **Docs:** `docs/audit.md` (old Crypto tool), `docs/plan.md` (product, tiers, content, data, legal, costs, names,
  order of work), decisions 0020 and 0021, the inherited decisions and architecture adapted.
- **Owner decision:** the repository stays public until a paid GitHub plan (decision 0021).
