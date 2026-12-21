-- 0013: how widely the listed coins move together (model crypto_breadth, decision 0029): breadth shares, equal-weighted
-- sector indices and a weekly correlation table, all from Bitstamp's closes and the coin universe.

create table models.crypto_breadth_daily (
  method_version    text             not null,
  day               date             not null,
  coins             integer          not null,   -- listed coins with a close that day
  above_50d         double precision,            -- share (0 to 1) closing above their 50-day average ...
  n_50d             integer          not null,   -- ... of this many that have one
  above_200d        double precision,
  n_200d            integer          not null,
  up_30d            double precision,            -- share whose close is above the close 30 days earlier
  n_up_30d          integer          not null,
  ahead_btc_90d     double precision,            -- share whose 90-day change is larger than bitcoin's
  n_ahead_btc_90d   integer          not null,
  avg_corr_btc_90d  double precision,            -- average 90-day correlation of daily log returns with bitcoin
  run_id            bigint           not null references models.runs,
  primary key (method_version, day)
);

create table models.crypto_sector_index (
  method_version  text             not null,
  sector          text             not null,     -- a sector of config/crypto_assets.yaml, or 'all'
  day             date             not null,
  level           double precision not null,     -- 100 on the sector's first day
  members         integer          not null,     -- coins whose change made the day's change
  ret_1d          double precision,              -- the day's change (none on the first day)
  run_id          bigint           not null references models.runs,
  primary key (method_version, sector, day)
);

create table models.crypto_correlation (
  method_version  text             not null,
  day             date             not null,     -- a Sunday
  pair_a          text             not null,     -- the more traded of the two that Sunday
  pair_b          text             not null,
  corr            double precision not null,
  run_id          bigint           not null references models.runs,
  primary key (method_version, day, pair_a, pair_b)
);

do $$
declare t text;
begin
  foreach t in array array['crypto_breadth_daily', 'crypto_sector_index', 'crypto_correlation'] loop
    execute format('alter table models.%I enable row level security', t);
    execute format('create policy web_read on models.%I for select to web_reader using (true)', t);
    execute format('grant select on models.%I to web_reader', t);
  end loop;
end $$;
