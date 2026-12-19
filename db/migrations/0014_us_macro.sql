-- 0014: US macro figures from the agencies themselves (decision 0029), for the macro charts.
--
-- Each source's own terms allow commercial use (config/sources.yaml): the Federal Reserve Board's H.4.1 balance sheet
-- (public domain, cite), the Treasury's Daily Treasury Statement (Fiscal Data: "non-commercial or commercial
-- purposes") and daily par yield curve (a US Government work), and the Bureau of Labor Statistics' CPI and
-- unemployment (public domain, cite). Not FRED's service, whose terms need written consent for commercial use.

create schema if not exists macro;

create table macro.observation (
  series         text             not null,   -- our name, e.g. fed_total_assets, tga, ust_10y, cpi (collectors/us_macro)
  day            date             not null,   -- the day the figure is for (a month's figures: the month's last day)
  value          double precision not null,   -- balances in millions of US dollars, rates in percent, CPI as its index level
  source_id      text             not null,   -- config/sources.yaml
  source_series  text,                        -- the publisher's own id for the series, where it has one
  raw_sha256     text             not null references ops.raw_objects,
  fetch_id       bigint           not null references ops.raw_fetches,
  fetched_at     timestamptz      not null,
  ingested_at    timestamptz      not null default now(),
  primary key (series, day)
);

create trigger observation_append_only before update or delete on macro.observation
  for each row execute function ops.forbid_change();

alter table macro.observation enable row level security;

-- us_macro: the macro series the charts show, as known on each day.
create table models.macro_series (
  method_version  text             not null,
  series          text             not null,   -- e.g. net_liquidity (US dollars), ust_10y (percent), cpi_yoy (percent)
  day             date             not null,
  value           double precision not null,
  run_id          bigint           not null references models.runs,
  primary key (method_version, series, day)
);

alter table models.macro_series enable row level security;
create policy web_read on models.macro_series for select to web_reader using (true);
grant select on models.macro_series to web_reader;
