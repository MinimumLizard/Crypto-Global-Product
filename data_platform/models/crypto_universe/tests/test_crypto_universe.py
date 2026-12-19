"""crypto_universe: the listing rules, the liquidity rank and deep coverage checked by hand; rows never change when
later days arrive; the excluded coins always match the coin register; and the model runs on a database."""
from __future__ import annotations

import datetime as dt

import pytest

from conftest import assert_point_in_time, model_parameters, run_models
from data_platform.models.crypto_universe import compute as cu

D0 = dt.date(2026, 1, 1)
P = model_parameters("crypto_universe")


def day(k: int) -> dt.date:
    return D0 + dt.timedelta(days=k)


def history(n: int, close: float, volume: float, start: dt.date = D0, skip: set[int] = frozenset()) -> dict:
    """n days of candles, a constant close and volume, with the days in `skip` missing (no trade, no candle)."""
    return {start + dt.timedelta(days=i): (close, volume) for i in range(n) if i not in skip}


def compute(closes: dict, as_of=None, **overrides) -> dict:
    from conftest import CryptoInputs

    rows = cu.compute(CryptoInputs(closes, {**P, **overrides}), as_of)["models.crypto_universe_daily"]
    return {(r["pair"], r["day"]): r for r in rows}


def test_dollar_volume_the_30_day_median_and_active_days():
    rows = compute({"btcusd": history(40, 100.0, 500.0, skip={35})})
    assert rows[("btcusd", day(0))]["dollar_volume"] == 50_000.0
    assert rows[("btcusd", day(28))]["med_dollar_volume_30d"] is None             # 29 days: not yet
    assert rows[("btcusd", day(29))]["med_dollar_volume_30d"] == 50_000.0
    assert ("btcusd", day(35)) not in rows                                         # no candle, no row ...
    assert rows[("btcusd", day(36))]["active_days_30d"] == 29                       # ... and a day without trades
    assert rows[("btcusd", day(39))]["history_days"] == 40


def test_each_listing_rule_and_its_reason():
    closes = {
        "btcusd": history(60, 100.0, 500.0),                       # US$50,000 a day: listed from day 30
        "pepeusd": history(60, 0.00001, 100_000.0),               # US$1 a day: too thin
        "zzzusd": history(60, 2.0, 10_000.0, skip=set(range(0, 60, 2))),   # trades every other day only
        "usdcusd": history(60, 1.0, 1e9),                          # a stablecoin, however busy
        "ethbtc": history(60, 0.05, 1e6),                          # not priced in dollars: not ranked at all
    }
    rows = compute(closes)
    assert rows[("btcusd", day(28))]["reason"] == "short_history" and not rows[("btcusd", day(28))]["eligible"]
    assert rows[("btcusd", day(29))]["reason"] is None and rows[("btcusd", day(29))]["eligible"]
    assert rows[("btcusd", day(28))]["listed_since"] is None and rows[("btcusd", day(59))]["listed_since"] == day(29)
    assert rows[("pepeusd", day(59))]["listed_since"] is None
    assert rows[("pepeusd", day(59))]["reason"] == "thin"
    assert rows[("zzzusd", day(59))]["reason"] == "inactive"            # 15 active days of 30
    assert rows[("usdcusd", day(59))]["reason"] == "excluded_kind"
    assert not any(pair == "ethbtc" for pair, _ in rows)


def test_the_rank_is_by_median_dollar_volume_and_only_for_listed_coins():
    closes = {"btcusd": history(40, 100.0, 1000.0), "ethusd": history(40, 10.0, 2000.0),
              "solusd": history(40, 10.0, 2000.0), "pepeusd": history(40, 0.001, 10.0)}
    rows = compute(closes)
    last = {pair: rows[(pair, day(39))] for pair in closes}
    assert last["btcusd"]["liquidity_rank"] == 1                    # US$100,000 a day
    assert last["ethusd"]["liquidity_rank"] == 2                    # US$20,000 a day, tied with SOL: by name
    assert last["solusd"]["liquidity_rank"] == 3
    assert last["pepeusd"]["liquidity_rank"] is None


def test_deep_coverage_starts_at_a_month_end_and_never_ends():
    # Jan 2026: AAA trades heavily, then (from Feb 15) hardly at all. It ranks second at the January month-end.
    aaa = {**history(45, 10.0, 10_000.0), **history(45, 10.0, 0.0, start=day(45))}
    closes = {"btcusd": history(90, 100.0, 10_000.0), "aaausd": aaa, "bbbusd": history(90, 1.0, 20_000.0)}
    rows = compute(closes, deep_top_n=2)
    assert rows[("btcusd", day(0))]["deep"] and rows[("btcusd", day(0))]["deep_since"] == D0     # a core pair
    jan31 = dt.date(2026, 1, 31)
    assert not rows[("aaausd", jan31 - dt.timedelta(days=1))]["deep"]
    assert rows[("aaausd", jan31)]["deep"] and rows[("aaausd", jan31)]["deep_since"] == jan31
    assert rows[("bbbusd", jan31)]["liquidity_rank"] == 3 and not rows[("bbbusd", jan31)]["deep"]
    # In March AAA is no longer listed (no trades), but it keeps its deep coverage.
    assert rows[("aaausd", day(89))]["reason"] == "inactive" and rows[("aaausd", day(89))]["deep"]


def test_rows_never_change_when_later_days_arrive():
    closes = {"btcusd": history(400, 100.0, 1000.0),
              "aaausd": {**history(200, 1.0, 50_000.0), **history(200, 1.0, 5.0, start=day(200))},
              "bbbusd": history(300, 3.0, 2_000.0, start=day(100)),
              "usdtusd": history(400, 1.0, 1e7)}
    for cut in (dt.date(2026, 2, 28), dt.date(2026, 7, 31), dt.date(2026, 9, 3)):
        assert_point_in_time(cu.compute, closes, {**P, "deep_top_n": 2}, cut,
                             {"models.crypto_universe_daily": ["pair", "day"]})


def test_the_excluded_coins_are_exactly_the_registers_non_coins():
    from data_platform.core import assets

    assert sorted(P["excluded_bases"]) == assets.register().excluded()


def test_the_core_pairs_are_the_collectors_dollar_core_pairs():
    from data_platform.collectors.bitstamp import parse

    assert P["core_pairs"] == [p for p in parse.CORE_PAIRS if p.endswith("usd")]


@pytest.mark.db
def test_the_model_runs_on_the_database_and_the_chart_library_follows_it(conn, store):
    from data_platform.collectors.bitstamp.collector import store as store_candles
    from data_platform.core import db

    now = dt.datetime(2026, 10, 18, 1, tzinfo=dt.timezone.utc)
    fetch_id, sha = db.record_fetch(conn, store, source_id="bitstamp", method="GET", url="https://x/", params={},
                                    http_status=200, body=b"{}", content_type="application/json", fetched_at=now)
    rows = []
    for pair, volume in (("btcusd", 1000.0), ("aaausd", 500.0), ("bbbusd", 0.01)):
        rows += [{"pair": pair, "day": day(i), "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0 + i,
                  "volume": volume} for i in range(70)]
    store_candles(conn, rows, fetch_id, sha, now)
    conn.commit()
    run_models(conn, ["crypto_universe", "crypto_charts"], {"crypto_universe": {"deep_top_n": 2}})
    deep = [r["pair"] for r in conn.execute(
        "select distinct pair from models.crypto_universe_daily where deep order by pair")]
    assert deep == ["aaausd", "btcusd"]                        # BBB trades about US$1 a day: never ranked
    charted = [r["pair"] for r in conn.execute("select distinct pair from models.crypto_charts_series order by pair")]
    assert charted == ["aaausd", "btcusd"]
