# 0028 — A market-wide coin universe: every Bitstamp dollar pair, listing rules, sectors, and market caps when keyed

- **Date:** 2026-12-19
- **Status:** Built, for the owners' review (pull request). The owner asked on 2026-12-19: "with the crypto code i
  dont like the selection of coins (i think theres less than 20 on there and we're kinda looking at the whole
  ecosystem arent we?)". How to cover the whole market was left to us; this records the choice.

## What was there

Exactly ten coins priced in US dollars (BTC, ETH, XRP, LTC, SOL, ADA, LINK, DOGE, AVAX, DOT) and ETH/BTC, typed into
four places: the collector (`parse.PAIRS`), the `crypto_charts` and `crypto_cycle` manifests, and the website
(`web/lib/crypto-display.ts`, with names in the message file). Nothing else was collected or shown.

## The choice: two layers, each from a source whose terms we already rely on

1. **Price history for every coin Bitstamp prices in dollars** (decision 0027 already lets us use Bitstamp).
   - The collector reads Bitstamp's own list of pairs each day (`/api/v2/trading-pairs-info/`), stores it
     (`crypto.pair_listing`), and collects every dollar pair except government currencies. A coin Bitstamp lists is
     collected the next day with its whole history; one it delists stops being collected, keeps its history, and is
     a note in the run's message, not a failure. The ten core pairs and ETH/BTC must stay listed, or the run fails.
   - **Listing rules** (model `crypto_universe`, from the candles alone, point in time): a month of history, trades on
     20 of the last 30 days, and a median day of US$10,000 on Bitstamp. Coins that fail are listed apart with the
     reason ("traded too thinly to list"); stablecoins and gold tokens are listed apart with their distance from the
     peg. Listed coins are ranked by their 30-day median dollar volume. The thresholds are round numbers chosen in
     advance, not tuned.
   - **Sectors** (`config/crypto_assets.yaml`, the coin register): our own one-line grouping of about 200 coins into
     13 sectors (payments, smart-contract platforms, scaling, DeFi, infrastructure, AI, gaming, meme, exchange,
     privacy, real-world assets, stablecoins, other). A coin the register does not name is still collected and shown,
     under its ticker, in "other"; `python -m data_platform.core.assets unclassified` lists them.
2. **The whole market by size** (the thousands of coins Bitstamp does not list): CoinMarketCap's free Basic plan,
   already in the source register as allowed for commercial display. A collector reads the 1,000 largest coins once a
   day (5 of the plan's 10,000 monthly credits a day); model `crypto_marketcap` gives each coin's rank, share and
   sector, the market's totals (bitcoin, ether, stablecoin and top-ten shares) and each sector's size. Built and
   tested, **switched off** until the owners create the free key (secret `COINMARKETCAP_API_KEY`) and CoinMarketCap
   confirms in writing that keeping a daily history is allowed (the letter is already drafted). The pages that use it
   show nothing of it until then.

## Trade-offs

- **Bitstamp's selection is not the whole market.** It lists on the order of a hundred coins; large coins it does not
  list appear only in layer 2, with today's figures but no long history. Paying for history on thousands of coins (CoinMarketCap Startup, US$79/month, plan §12.2) remains the
  owners' call; it would slot in as a third collector feeding the same tables.
- **One exchange's volume decides the order.** The "#" column is the rank by trading on Bitstamp, not by market
  capitalisation; once layer 2 is on, the market-cap column sits beside it. The pages say which is which.
- **Storage.** The chart library stores about 25 lines per coin per day, so it cannot cover every coin on Supabase's
  free 500 MB. It covers "deep coverage": the ten core coins and any coin that has ranked in the top 25 by trading on a
  month-end. Coverage only grows (the model framework deletes rows that disappear, so a coin leaving and re-entering
  would churn revisions). Expect roughly 30 to 45 coins; `deep_top_n` in `crypto_universe`'s manifest is the dial. The
  light models (prices, listing) cover every coin.
- **First run after merging** backfills every newly discovered pair from 2011 (about six requests a pair at one a
  second): roughly 10 to 15 minutes once, inside the job's 45-minute limit. Daily runs stay at about one request a pair.
- **Point in time is kept.** Listing, rank and coverage for day D use candles up to D only (tested); a coin's sector
  comes from the register as it stands, so a reclassification is a correction recorded as a revision.

## Not done (left for the owners)

- Switching on CoinMarketCap (key, written confirmation, then `enabled: true` in `config/sources.yaml`).
- A paid long history for coins outside Bitstamp.
- Bitstamp's network host could not be reached from the session that built this, so the live pair count is not
  measured here: the first scheduled run reports it ("N daily candles added up to D for P pairs").
