-- 0012: a coin event feed (decision 0029).
--
-- News sites' terms forbid republishing their articles (CoinDesk's: "personal, informational, and non-commercial
-- purposes only"), so the feed is built from what we may use: our own data (listings, record closes, large moves,
-- coverage), and the US Securities and Exchange Commission's press releases, which the SEC says "may be copied or
-- further distributed ... without the SEC's permission".

-- ===== Facts =================================================================================================

create table crypto.regulator_release (
  agency       text         not null check (agency in ('sec', 'cftc')),
  guid         text         not null,          -- the feed's id for the release (its address when it has no other)
  published_at timestamptz  not null,
  title        text         not null,
  link         text         not null,
  summary      text,
  raw_sha256   text         not null references ops.raw_objects,
  fetch_id     bigint       not null references ops.raw_fetches,
  fetched_at   timestamptz  not null,
  ingested_at  timestamptz  not null default now(),
  primary key (agency, guid)
);

create trigger regulator_release_append_only before update or delete on crypto.regulator_release
  for each row execute function ops.forbid_change();

alter table crypto.regulator_release enable row level security;

-- ===== Model outputs ==========================================================================================

-- crypto_events: what happened to each coin, as known on the day it happened.
create table models.crypto_events (
  method_version  text             not null,
  pair            text             not null,
  day             date             not null,
  kind            text             not null check (kind in ('first_close', 'listed', 'unlisted', 'deep_coverage',
                                                           'record_close', 'big_rise', 'big_fall', 'drawdown_50',
                                                           'drawdown_75', 'exchange_added', 'exchange_removed',
                                                           'halving')),
  value           double precision,              -- the figure the event is about (a close, a return, a drawdown)
  detail          text,                          -- a code, e.g. the reason a coin stopped being listed
  run_id          bigint           not null references models.runs,
  primary key (method_version, pair, day, kind)
);

-- crypto_events: US regulators' releases about crypto-assets, and the coins each one names.
create table models.crypto_regulator_news (
  method_version  text             not null,
  agency          text             not null,
  guid            text             not null,
  day             date             not null,      -- the UTC day it was published
  title           text             not null,
  link            text             not null,
  pairs           text[]           not null default '{}',   -- the coins it names (empty: about crypto in general)
  run_id          bigint           not null references models.runs,
  primary key (method_version, agency, guid)
);

do $$
declare t text;
begin
  foreach t in array array['crypto_events', 'crypto_regulator_news'] loop
    execute format('alter table models.%I enable row level security', t);
    execute format('create policy web_read on models.%I for select to web_reader using (true)', t);
    execute format('grant select on models.%I to web_reader', t);
  end loop;
end $$;
