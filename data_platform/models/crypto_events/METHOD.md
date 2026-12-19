# What happened to each coin (crypto_events)

## What it shows

A dated list of what happened to each coin, in plain terms: when its price history starts, when it became listed (or
stopped being listed) beside the other coins, when the chart library began covering it in full, a new highest close
after a quiet spell, an unusually large one-day move, a fall to half (or a quarter) of its highest close, Bitstamp
adding or removing it, and bitcoin's halvings. Beside them, the US Securities and Exchange Commission's press releases
that mention crypto-assets, with the coins they name.

It is not a news service. News sites' terms do not allow their articles to be republished, so every entry here comes
from data we may use: our own prices and lists, and the SEC's public releases. An event describes what happened; it is
not a forecast, and it says nothing about what anyone should do.

## Inputs

- Bitstamp's daily candles (`crypto.ohlc_daily`) and its daily list of pairs (`crypto.pair_listing`).
- The coin universe (`crypto_universe` 1.0.0): which coins are listed on each day, and their deep coverage.
- The SEC's press releases (`crypto.regulator_release`), from its RSS feed. The SEC says the information on sec.gov
  "may be copied or further distributed by users of the web site without the SEC's permission"; the site cites it.

## Method (version 1.0.0)

For each coin priced in US dollars, on each day D:

| Event | When |
|---|---|
| `first_close` | The coin's first close in our data. |
| `listed` / `unlisted` | The first day it passes the listing rules after a day it did not, and the reverse (with the rule it failed). |
| `deep_coverage` | The day the chart library began covering it every day (not repeated for the core coins). |
| `record_close` | A close above every earlier close, if the last such close was at least 30 days before (`record_gap_days`), once the coin has 90 days of closes. Repeated highs in a rally are one event, not dozens. |
| `big_rise` / `big_fall` | A one-day change whose log return is at least 4 times the standard deviation of the previous 90 daily log returns (60 at least), and at least 10% either way. The value is the day's change. |
| `drawdown_50` / `drawdown_75` | The first close at least 50% (75%) below the highest close to date, after a close above that line. |
| `exchange_added` / `exchange_removed` | Between two days on which Bitstamp's list was read: the pair appears, or disappears (or its trading is switched off). |
| `halving` | Bitcoin's block subsidy halving, on the UTC day of the block. |

Price events (`record_close`, the moves and the drawdowns) count only on days the coin is listed: on a thinly traded
coin one order can move the price a long way, and that is not news.

**Regulator releases.** A release is kept when its title or summary uses one of the `market_terms` (case ignored,
whole words), and it names a coin when it uses one of that coin's `coin_terms` (case kept, whole words; only names
that cannot be mistaken for ordinary words). The title and link are the SEC's own.

Every event for day D uses data up to D only, so an event never changes or disappears once it is recorded (tested).

## Limits

- **One exchange.** Moves and highs are Bitstamp's closes; other venues differ.
- **Not every event that matters.** Upgrades, hacks, lawsuits elsewhere and company news are not covered unless the
  SEC issues a release about them.
- **Word matching is simple.** A release that mentions a coin in passing is tagged with it; one that refers to a coin
  only by a name not in the list is not.
- **Bitstamp's list is read from decision 0028 onwards**, so additions and removals before then are not recorded.

## Sources

Bitstamp OHLC data and trading pairs: https://www.bitstamp.net/api/ . SEC press releases:
https://www.sec.gov/rss/news/press.xml ; SEC privacy and use of information: https://www.sec.gov/privacy .
