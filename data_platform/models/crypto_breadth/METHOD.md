# How widely the coins move together (crypto_breadth)

## What it shows

A price chart of one coin cannot say whether the rest of the market is doing the same thing. This model looks across
every coin the site lists (model crypto_universe) and measures, each day, how many of them are rising, how closely they
follow bitcoin, and how each sector has done as a group. It describes the past; it is not a forecast and is not a
signal to do anything.

## Inputs

- Bitstamp's daily closes (`crypto.ohlc_daily`) for every pair priced in US dollars.
- The coin universe's daily list (`models.crypto_universe_daily`, version 1.0.0): which coins were listed each day,
  and their rank by how much they trade. Stablecoins, tokens pegged to gold and government currencies are never
  listed, so they never count here.
- The coin register (`crypto.asset_register`, copied from `config/crypto_assets.yaml`): each coin's sector.

## Method (version 1.0.0)

**Breadth, daily.** On each day D, among the coins listed on D that have a close on D:

- *Above the 50-day (200-day) average*: the share whose close is above the simple average of its last 50 (200) daily
  closes. Only coins with 50 (200) closes are measured.
- *Up over 30 days*: the share whose close is above its close 30 days earlier.
- *Ahead of bitcoin over 90 days*: among coins other than bitcoin, the share whose change over the last 90 days is
  larger than bitcoin's change over the same days.
- *Average correlation with bitcoin*: for each coin other than bitcoin, the correlation of its daily log returns with
  bitcoin's over the last 90 days (at least 60 days on which both traded); then the plain average across coins.

Each share is the number of coins meeting the test divided by the number that could be measured. It is left empty
when fewer than 5 coins can be measured, because a share of two or three coins says little. The counts are stored
with each share.

**Sector indices, daily.** For each sector of the coin register, and for all listed coins together ("all"), the
index's change on day D is the plain (equal-weighted) average of the day's change of every coin in the group that was
listed on day D − 1 and has closes on both days. Membership therefore changes as coins join and leave the list, and a
coin counts only from the day after it is first listed. The index starts at 100 on the first day at least 3 such coins
can be measured, and multiplies by (1 + the day's average change) after that. A day with fewer than 3 is not shown, and
the index carries on from its last value.

Equal weights mean a small coin counts as much as a large one, which shows how the typical coin in a sector did. That
is different from an index weighted by market size, which mostly shows the largest coin.

**Correlation table, Sundays.** On each Sunday, the 20 coins with the best rank by trading that day: for each pair of
them, the correlation of daily log returns over the last 90 days, with at least 60 days on which both traded.

## Point in time

Every figure for day D uses closes and listings up to D only, so it does not change when later days arrive (the tests
check this). One exception: a coin's sector is the register's current one. If the register moves a coin to another
sector, both sectors' histories are recomputed, and the framework keeps the old rows as revisions.

## Limits

- Bitstamp lists fewer coins than the whole market, and its list changed over the years: the early years have only a
  handful of coins, so the shares and indices there rest on few coins (the counts show how few).
- Prices are Bitstamp's alone, and a coin that trades little can move a lot in one day; the listing rules keep the
  thinnest coins out, but an equal-weighted index still feels a small coin's jumps.
- Correlation measures whether daily moves line up, not their size, and it changes over time.
