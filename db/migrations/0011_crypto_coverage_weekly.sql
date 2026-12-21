-- 0011: the chart library for every listed coin (decision 0029).
--
-- crypto_universe records, for each coin, the first day it passed the listing rules (listed_since). The chart library
-- covers every coin listed on or before a day: daily figures for the coins in deep coverage, and figures for Sundays
-- only for the rest, which keeps the storage within the database's free plan. Like deep coverage, a coin once listed
-- stays covered, so no published row is ever removed.

alter table models.crypto_universe_daily add column listed_since date;   -- the first day it was eligible; null before
