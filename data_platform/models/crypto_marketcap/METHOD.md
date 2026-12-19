# The whole crypto market by size (crypto_marketcap)

## What it shows

Our price history comes from one exchange, Bitstamp, which lists about a hundred coins. Thousands more exist. This
model describes the whole market on each day: the 1,000 largest crypto-assets by market capitalisation, each coin's
share of their total, the sector it belongs to, and the totals: how large the market is, how much of it is bitcoin,
ether or stablecoins, and how large each sector is.

These are descriptions of the market on a given day. They are not forecasts, and size says nothing about whether a
coin is any good.

## Inputs

- **CoinMarketCap's latest listings** (`crypto.market_snapshot`), read once a day: for each of the 1,000 largest coins,
  its price in US dollars, market capitalisation (price × circulating supply, as CoinMarketCap counts the supply),
  fully diluted value (price × the most coins that can ever exist, or the total supply), 24-hour trading volume across
  the exchanges CoinMarketCap follows, its supplies, its changes over 24 hours, 7 and 30 days, and CoinMarketCap's own
  descriptive tags. Data provided by CoinMarketCap.com.
- **The coin register** (`config/crypto_assets.yaml`, copied to `crypto.asset_register` before each run): our own
  names, sectors and kinds for the coins we describe.
- **Bitstamp's candles** (`crypto.ohlc_daily`): only to know which coins also have a long price history on this site.

## Method (version 1.0.0)

For each UTC day with a snapshot:

- **Rank** = the coin's place by market capitalisation among that day's coins (1 = largest). Coins with no market
  capitalisation (CoinMarketCap cannot count their supply) come last, in CoinMarketCap's own order.
- **Share** (also called dominance) = the coin's market capitalisation ÷ the sum of every coin's in the snapshot.
- **Sector and kind**: the coin register's, when it names the coin's ticker. Otherwise, from CoinMarketCap's tags:
  a stablecoin tag makes it a stablecoin; a tag for tokenised gold or commodities makes it a pegged token; otherwise
  the first matching rule in `tag_sectors` (memes before platforms, so a meme coin on its own network is a meme
  coin), or "other". Tickers are not unique: when two coins share one, only the larger takes the register's entry.
- **Price history on this site**: a coin is linked to the Bitstamp pair `<ticker>usd` when that pair had a candle in
  the seven days up to the snapshot (only the larger of two coins with the same ticker).
- **Totals**: the number of coins with a market capitalisation, their total market capitalisation and 24-hour volume,
  and the shares of bitcoin, ether, all stablecoins and the ten largest coins.
- **Sectors**: each sector's coins, total market capitalisation and share, and its change over 24 hours and 7 days,
  each coin weighted by its market capitalisation (so the largest coins move a sector most).

Each day uses that day's snapshot only, so a day's rows do not change when later days arrive (tested).

## Limits

- **The 1,000 largest coins, not every coin.** The total is the sum over the snapshot; the many coins outside it are
  very small, so they change the total by little, but it is not every coin that exists.
- **Market capitalisation depends on circulating supply as CoinMarketCap counts it**, which is an estimate for many
  coins (coins held by a project's team or locked in contracts may or may not be counted). It measures size at
  today's price, not what all of them would fetch if they changed hands at once.
- **Prices here are CoinMarketCap's averages across exchanges**, so they differ a little from the Bitstamp closes on
  the rest of the site, and they are taken when the snapshot is read (shortly after 00:00 UTC), not at a day's close.
- **Volume across many exchanges** includes venues whose reported volume is hard to check.
- **History begins on the first day we read a snapshot**: CoinMarketCap's free plan gives today's figures only.

## Sources

CoinMarketCap API, Basic plan, "Listings Latest": https://coinmarketcap.com/api/documentation/v1/ . Data provided by
CoinMarketCap.com. The Basic plan's commercial terms allow display in a product like this one; the owners confirm in
writing before it is switched on (config/sources.yaml).
