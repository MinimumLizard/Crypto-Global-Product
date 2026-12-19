# Which coins are listed (crypto_universe)

## What it shows

Bitstamp lists many more coins than the ten the site started with, and it adds and removes coins over time. This
model decides, every day and from the trading record alone, which coins priced in US dollars trade enough to be listed
beside the others, and ranks them by how much they trade. It does not judge whether a coin is any good: a coin is
listed because people trade it on our price source, not because of anything about its project.

It also decides which coins the chart library covers in full ("deep coverage"), because its many lines per coin per
day cannot be stored for every coin.

These are descriptions of past trading. They are not forecasts and say nothing about what prices will do.

## Inputs

Bitstamp's daily candles (`crypto.ohlc_daily`) for every pair the collector gathers: since decision 0028, every pair
Bitstamp lists in US dollars, discovered from Bitstamp's own list each day. The close is the last traded price of the
UTC day and the volume is the amount of the coin traded that day, both on Bitstamp alone.

## Method (version 1.0.0)

For each pair priced in US dollars, on each day D it has a candle:

- **Dollar volume** = the day's volume × its close. A calendar day without a candle counts as a day without trades
  (zero), not as an unknown day.
- **Median dollar volume, 30 days**: the median of the last 30 calendar days' dollar volume, D included. None until
  the pair has 30 days of history. The median is used rather than the average so that one very busy day cannot make
  a quiet coin look busy.
- **Active days, 30 days**: of the last 30 calendar days, how many had any trade.
- **History**: the number of days from the pair's first candle to D, both included.

A coin is **listed** (eligible) on day D when it passes every rule below. When it fails, the first failed rule is
recorded as the reason:

| Rule | Parameter (1.0.0) | Reason if failed |
|---|---|---|
| It is a freely floating crypto-asset: not a stablecoin, a token pegged to gold, or a government currency (the coin register, `config/crypto_assets.yaml`) | `excluded_bases` | `excluded_kind` |
| It has at least a month of closes | `min_history_days`: 30 | `short_history` |
| It traded on at least 20 of the last 30 days | `min_active_days_30d`: 20 | `inactive` |
| Its median day of the last 30 saw at least US$10,000 change hands | `min_median_dollar_volume_30d`: 10,000 | `thin` |

**Liquidity rank**: on each day, the listed coins are ranked by their 30-day median dollar volume, largest first
(1 = the most traded); two coins with exactly the same figure are ordered by pair name. A coin that is not listed has
no rank.

**Listed since**: the first day the coin passed every rule. A coin that later fails a rule keeps this date: it marks
the start of the chart library's weekly coverage (below), which never ends.

**Deep coverage** (the chart library, models `crypto_charts` and `crypto_cycle`, with a figure for every day):

- the ten core pairs (`core_pairs`) are always covered, from their first day;
- any other coin is covered from the first month-end on which its liquidity rank was 25 or better (`deep_top_n`);
- once covered, a coin stays covered, even if it later trades less or is delisted. Its history is never taken away.

**Weekly coverage** (decision 0029): every other coin listed on or before a day is covered by the chart library too,
with the figures for Sundays only (each a Monday-to-Sunday week's close). The figures are the same as daily coverage
would give on those days; only the days in between are not stored, so the library fits the database's free plan.

Every value for day D uses candles up to D only, so a day's row does not change when later days arrive (tested).
When a coin enters either kind of coverage, its history appears at once, from its first close; each of those rows
still uses only the closes up to its own day.

## Why these rules

- **Thinly traded prices mislead.** On a day with a few hundred dollars of trading, one order can move the close by
  a large amount, so a "return" or a "volatility" for that coin describes a handful of trades rather than a market.
  Listing only coins with real trading keeps the table's columns comparable.
- **Stablecoins are not left out to hide them**: their price is meant not to move, so their "returns" are only noise
  around a peg. They are listed on their own, with their distance from it.
- **The thresholds are round numbers chosen in advance**, not fitted to make any coin appear or disappear. They are
  parameters: changing one is a new method version.

## Limits

- **One exchange.** Volume and closes are Bitstamp's alone. A coin that trades heavily elsewhere but little on
  Bitstamp is ranked low here, and the rank is not a ranking by market capitalisation (which needs a source of
  circulating supply; decision 0028).
- **Bitstamp's selection.** Coins Bitstamp does not list are not covered at all. Bitstamp lists far fewer coins than
  exist; most coins outside its list are very small.
- **Volume in dollars is approximate**: the day's whole volume is valued at its close.
- **Deep coverage depends on history**: a coin that ranks highly today but never did before is covered from this
  month-end on (its chart history then appears in full, from its first day).
