-- 0010: the whole crypto market, from CoinMarketCap's latest listings (decision 0028).
--
-- Bitstamp's candles give a long price history for the coins it lists (about a hundred). Market capitalisation,
-- supply and the thousands of coins Bitstamp does not list need another source: CoinMarketCap's free Basic plan,
-- whose commercial terms allow display in a product like this one. The collector (collectors/coinmarketcap) is
-- switched off until the owners create the key and confirm the terms in writing (config/sources.yaml).
--
-- Facts: one snapshot of the 1,000 largest coins per UTC day, append-only like every fact table.

create table crypto.market_snapshot (
  cmc_id                    integer          not null,   -- CoinMarketCap's id for the coin (symbols are not unique)
  day                       date             not null,   -- the UTC day of the snapshot
  snapshot_at               timestamptz      not null,   -- CoinMarketCap's status.timestamp
  symbol                    text             not null,
  name                      text             not null,
  slug                      text             not null,
  cmc_rank                  integer          not null check (cmc_rank > 0),
  price                     double precision not null check (price > 0),     -- US dollars
  volume_24h                double precision check (volume_24h >= 0),
  market_cap                double precision check (market_cap >= 0),
  fully_diluted_market_cap  double precision check (fully_diluted_market_cap >= 0),
  circulating_supply        double precision check (circulating_supply >= 0),
  total_supply              double precision check (total_supply >= 0),
  max_supply                double precision check (max_supply >= 0),  -- null: no cap
  ret_24h                   double precision,            -- fractions (CoinMarketCap gives per cent)
  ret_7d                    double precision,
  ret_30d                   double precision,
  tags                      text[]           not null default '{}',
  date_added                date,
  quote_updated_at          timestamptz,
  raw_sha256                text             not null references ops.raw_objects,
  fetch_id                  bigint           not null references ops.raw_fetches,
  fetched_at                timestamptz      not null,
  ingested_at               timestamptz      not null default now(),
  primary key (cmc_id, day)
);

create trigger market_snapshot_append_only before update or delete on crypto.market_snapshot
  for each row execute function ops.forbid_change();

alter table crypto.market_snapshot enable row level security;

-- ===== Model outputs ==========================================================================================

-- crypto_marketcap: each coin in the day's snapshot, with its sector and the Bitstamp pair that has its price history.
create table models.crypto_marketcap_daily (
  method_version            text             not null,
  cmc_id                    integer          not null,
  day                       date             not null,
  rank                      integer          not null,   -- by market capitalisation among the day's coins (1 = largest)
  symbol                    text             not null,
  name                      text             not null,
  sector                    text             not null,   -- the coin register's sector, or one read from CoinMarketCap's tags
  kind                      text             not null check (kind in ('coin', 'stablecoin', 'pegged')),
  price                     double precision not null,
  market_cap                double precision,
  share                     double precision,            -- market_cap / the day's total (dominance)
  fully_diluted_market_cap  double precision,
  volume_24h                double precision,
  circulating_supply        double precision,
  max_supply                double precision,
  ret_24h                   double precision,
  ret_7d                    double precision,
  ret_30d                   double precision,
  pair                      text,                        -- the Bitstamp dollar pair with this coin's history, if any
  run_id                    bigint           not null references models.runs,
  primary key (method_version, cmc_id, day)
);

-- crypto_marketcap: the day's totals across the snapshot.
create table models.crypto_market_totals (
  method_version     text             not null,
  day                date             not null,
  coins              integer          not null,          -- coins with a market capitalisation in the snapshot
  total_market_cap   double precision not null,          -- their sum, US dollars
  total_volume_24h   double precision not null,
  btc_share          double precision,                   -- bitcoin's share of the total (dominance)
  eth_share          double precision,
  stablecoin_share   double precision,                   -- stablecoins' share of the total
  top10_share        double precision,                   -- the ten largest coins' share
  run_id             bigint           not null references models.runs,
  primary key (method_version, day)
);

-- crypto_marketcap: each sector's market capitalisation on the day.
create table models.crypto_sector_caps (
  method_version     text             not null,
  day                date             not null,
  sector             text             not null,
  coins              integer          not null,
  market_cap         double precision not null,
  share              double precision not null,          -- of the day's total
  ret_24h            double precision,                   -- market-cap weighted change of the sector's coins
  ret_7d             double precision,
  run_id             bigint           not null references models.runs,
  primary key (method_version, day, sector)
);

do $$
declare t text;
begin
  foreach t in array array['crypto_marketcap_daily', 'crypto_market_totals', 'crypto_sector_caps'] loop
    execute format('alter table models.%I enable row level security', t);
    execute format('create policy web_read on models.%I for select to web_reader using (true)', t);
    execute format('grant select on models.%I to web_reader', t);
  end loop;
end $$;

-- ===== The coin register, mirrored for the models ===============================================================
--
-- config/crypto_assets.yaml (names, sectors, kinds) is copied here at the start of every model run
-- (data_platform/core/assets.py: sync), because a model may read only the database. It is configuration, not facts:
-- git keeps its history, and each model run fingerprints the rows it read. The website does not read it.
create table crypto.asset_register (
  symbol      text        primary key,             -- Bitstamp's base symbol, lower case
  name        text        not null,
  sector      text        not null,
  kind        text        not null check (kind in ('coin', 'stablecoin', 'pegged', 'fiat')),
  synced_at   timestamptz not null default now()
);

alter table crypto.asset_register enable row level security;
