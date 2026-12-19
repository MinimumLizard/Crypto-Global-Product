-- 0009: a market-wide coin universe (decision 0028).
--
-- Until now the Bitstamp collector fetched a fixed list of ten coins. It now reads Bitstamp's own list of trading
-- pairs every day and collects every pair priced in US dollars, so a coin Bitstamp lists is collected without a code
-- change. What Bitstamp listed on each day is kept, as facts, in crypto.pair_listing: the day a coin appeared, the day
-- trading in it was switched off, and the day it disappeared from the list can all be read back later.
--
-- crypto_universe then decides, day by day and from the candles alone, which of those coins trade enough to be
-- shown beside the others (point in time, like every model output).

-- ===== Facts =================================================================================================

create table crypto.pair_listing (
  pair         text         not null,     -- Bitstamp's url_symbol, e.g. btcusd
  day          date         not null,     -- the UTC day the list was read
  name         text         not null,     -- e.g. BTC/USD
  base         text         not null,     -- e.g. btc
  quote        text         not null,     -- e.g. usd
  trading      boolean      not null,     -- Bitstamp's "trading": Enabled
  description  text,                      -- e.g. "Bitcoin / U.S. dollar"
  raw_sha256   text         not null references ops.raw_objects,
  fetch_id     bigint       not null references ops.raw_fetches,
  fetched_at   timestamptz  not null,
  ingested_at  timestamptz  not null default now(),
  primary key (pair, day)
);

create trigger pair_listing_append_only before update or delete on crypto.pair_listing
  for each row execute function ops.forbid_change();

alter table crypto.pair_listing enable row level security;

-- ===== Model outputs ==========================================================================================

-- crypto_universe: for every coin priced in US dollars, on every day it has a candle, how much it traded and whether
-- it trades enough to be listed with the others. Every value for day D uses candles up to D only.
create table models.crypto_universe_daily (
  method_version          text             not null,
  pair                    text             not null,
  day                     date             not null,
  close                   double precision not null,
  dollar_volume           double precision not null,   -- the day's volume times its close, in US dollars
  med_dollar_volume_30d   double precision,            -- median of the last 30 days' dollar volume
  active_days_30d         integer          not null,   -- of the last 30 days, how many had any trade
  history_days            integer          not null,   -- days from the first candle to this one, both included
  eligible                boolean          not null,   -- passes every rule in METHOD.md
  reason                  text             check (reason in ('excluded_kind', 'short_history', 'inactive', 'thin')),
  liquidity_rank          integer,                     -- 1 = the most traded eligible coin that day; null if not eligible
  deep                    boolean          not null,   -- covered by the chart library (METHOD.md: "deep coverage")
  deep_since              date,                        -- the first day it was
  run_id                  bigint           not null references models.runs,
  primary key (method_version, pair, day),
  check ((eligible and reason is null and liquidity_rank is not null)
         or (not eligible and reason is not null and liquidity_rank is null))
);

alter table models.crypto_universe_daily enable row level security;
create policy web_read on models.crypto_universe_daily for select to web_reader using (true);
grant select on models.crypto_universe_daily to web_reader;
