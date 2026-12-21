# 0029 — Charts for every listed coin, a coin event feed, market breadth and sector indices, and US macro charts

- **Date:** 2026-12-19
- **Status:** Built, for the owners' review (one pull request, one commit per part). After decision 0028 the owner
  asked whether the in-depth analysis now covers every coin, whether we can match CoinGecko's daily news, and how to
  grow without depending on a CoinMarketCap key. Offered four builds, the owner chose "All four".

## 1. Charts for every listed coin

- **The problem:** the chart library (`crypto_charts`, `crypto_cycle`) covered only "deep coverage" coins (the ten
  core coins plus any coin in the top 25 on a month-end). Storing every line for every listed coin every day would be
  about 3 million rows, roughly 0.5 GB at the 159 bytes a row measured locally: the whole of Supabase's free 500 MB.
- **The choice:** deep-coverage coins keep daily rows; every other coin that has ever been listed gets the same lines
  on **Sundays only** (about a seventh of the rows). The coin universe records `listed_since` (migration 0011), and the
  models read it through `weekly_pairs: listed`. Listing, like deep coverage, never ends, so rows are never deleted.
  A coin's lines appear, back-dated over its whole history, the day it is first listed; this is documented and the
  point-in-time tests use cuts after a listing.
- **On the site:** coin pages say when a coin is covered weekly; chart pages switch from tabs to a drop-down beyond
  12 coins.

## 2. A coin event feed (`crypto_events`, free)

- **Why not news:** CoinDesk's terms allow "personal, informational, and non-commercial purposes only" and forbid
  automated access; the aggregators were ruled out earlier (docs/research). Republishing articles is not open to us.
- **What we may use:** our own data, and the US Securities and Exchange Commission's press releases, which "may be
  copied or further distributed by users of the web site without the SEC's permission" with a citation (collector
  `us_regulators`, one request a run). The CFTC's releases are public domain too, but its feeds are paused.
- **Events:** first close, joining and leaving the list (with the reason), deep coverage, a new highest close after 30
  days without one, an unusually large day (at least 4 standard deviations of the previous 90 days and at least 10%),
  falls of 50% and 75% from the highest close, Bitstamp adding or removing a pair, and bitcoin's halvings. Releases are
  kept if they mention crypto-assets and tagged with the coins they name (whole words, case kept for coin names).
- **On the site:** "What happened" on each coin page, "Latest events" on the markets page, the week's events in the
  e-mail, `/api/v1/crypto/events`.

## 3. Market breadth, sector indices and a correlation table (`crypto_breadth`, Charts plan, a week late for free)

- Breadth across the listed coins: above the 50- and 200-day averages, up over 30 days, ahead of bitcoin over 90 days,
  average 90-day correlation with bitcoin; shown once 5 coins can be measured.
- An equal-weighted index per sector and for all listed coins, membership point in time (listed the day before),
  starting at 100 once 3 coins can be measured. Equal weights show the typical coin, which is what a sector view is
  for; a size-weighted view needs market caps (decision 0028's CoinMarketCap layer).
- Every Sunday, a 90-day correlation table of the 20 most traded listed coins.
- The tier follows `crypto_cycle`'s pattern; the owners can move it in `config/entitlements.yaml`.

## 4. US macro charts (`us_macro`, Charts plan, a week late for free)

- **Sources, all with terms that allow commercial use** (config/sources.yaml): the Fed's H.4.1 (public domain, cite),
  the Treasury's Daily Treasury Statement (Fiscal Data: commercial use allowed) and par yield curve (a US Government
  work), and the BLS (public domain, cite, plus its "cannot vouch" sentence). Not FRED's service.
- **The Fed's Data Download Program is being retired:** "Build Your Package" is gone, its package links stop on 31
  March 2027, and the Board points to the XML on its release pages. The collector reads `FRB_h41_xml.zip` from the
  H.4.1 page, weekly. Total assets is the Board's series RESPPANWW; reverse repurchase agreements are found by their
  line in the release ("Reverse repurchase agreements: Wednesday level", not its foreign-official part), and the run
  fails listing the candidates if that line cannot be told apart, so the first live run confirms it.
- **BLS version 1** needs no key (version 2's key would be sent in the request and archived with it). It returns three
  years per series; the daily runs build history from there.
- **Net liquidity** = total assets − the Treasury General Account − reverse repos, each Wednesday. Also yields and
  the curve against a year earlier, the 10y−2y and 10y−3m spreads, CPI and core CPI over 12 months, unemployment.
- **Not built:** M2 (the H.6 release, the same XML route); the "money supply" chart stays planned.

## What this session could not do

This session's network cannot reach Bitstamp, sec.gov, the Treasury or the BLS, so every collector is tested on
constructed files in each source's documented shape. The first scheduled runs are the real test; each fails with a
reason rather than storing a guess.
