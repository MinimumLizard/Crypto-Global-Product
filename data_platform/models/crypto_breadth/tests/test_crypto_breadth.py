"""crypto_breadth: breadth shares, sector indices and the correlation table by hand; only listed coins count; rows
never change when later days arrive; and a run on the database."""
from __future__ import annotations

import datetime as dt
import math

import numpy as np
import pytest

from conftest import model_parameters
from data_platform.models.crypto_breadth import compute as cb

P = model_parameters("crypto_breadth")
D0 = dt.date(2026, 1, 4)        # a Sunday


def day(k):
    return D0 + dt.timedelta(days=k)


REGISTER = [{"symbol": "btc", "sector": "payments", "kind": "coin"}, {"symbol": "ltc", "sector": "payments", "kind": "coin"},
            {"symbol": "xrp", "sector": "payments", "kind": "coin"}, {"symbol": "eth", "sector": "platforms", "kind": "coin"},
            {"symbol": "sol", "sector": "platforms", "kind": "coin"}, {"symbol": "ada", "sector": "platforms", "kind": "coin"},
            {"symbol": "usdc", "sector": "stablecoins", "kind": "stablecoin"}]


class Inputs:
    """closes {pair: {day: close}}; listed {pair: first listed day} (listed from then on); rank by order given."""

    def __init__(self, closes, listed, params=None):
        self.closes, self.listed = closes, listed
        self.params = {**P, **(params or {})}

    def rows(self, dataset, columns="*", where="", params=(), order_by="", group_by=""):
        as_of = params[0] if params else None
        if dataset == "crypto.ohlc_daily":
            return [{"pair": p, "day": d, "close": c} for p in sorted(self.closes)
                    for d, c in sorted(self.closes[p].items()) if as_of is None or d <= as_of]
        if dataset == "models.crypto_universe_daily":
            order = list(self.listed)
            return [{"pair": p, "day": d, "eligible": p in self.listed and d >= self.listed[p],
                     "liquidity_rank": order.index(p) + 1 if p in self.listed and d >= self.listed[p] else None}
                    for p in sorted(self.closes) for d in sorted(self.closes[p]) if as_of is None or d <= as_of]
        if dataset == "crypto.asset_register":
            return REGISTER
        raise AssertionError(dataset)


def walk(seed, n, drift=0.0, vol=0.03, start=100.0):
    rng = np.random.default_rng(seed)
    return {day(i): float(v) for i, v in enumerate(start * np.exp(np.cumsum(rng.normal(drift, vol, n))))}


def by_day(rows, d):
    return next(r for r in rows if r["day"] == d)


def test_breadth_shares_by_hand():
    n = 260
    up = {day(i): 100.0 * 1.01 ** i for i in range(n)}            # always above its averages, always ahead
    down = {day(i): 100.0 * 0.99 ** i for i in range(n)}
    closes = {"btcusd": {day(i): 100.0 * 1.001 ** i for i in range(n)},
              "ethusd": up, "solusd": up, "adausd": down, "xrpusd": down, "ltcusd": up,
              "usdcusd": {day(i): 1.0 for i in range(n)}}
    listed = {p: D0 for p in ("btcusd", "ethusd", "solusd", "adausd", "xrpusd", "ltcusd")}    # never the stablecoin
    out = cb.compute(Inputs(closes, listed), None)["models.crypto_breadth_daily"]
    last = by_day(out, day(n - 1))
    assert last["coins"] == 6 and last["n_200d"] == 6
    assert last["above_200d"] == pytest.approx(4 / 6) and last["above_50d"] == pytest.approx(4 / 6)
    assert last["up_30d"] == pytest.approx(4 / 6)
    assert last["ahead_btc_90d"] == pytest.approx(3 / 5) and last["n_ahead_btc_90d"] == 5
    # before 200 days nobody has a 200-day average: no share, and none below five measurable coins
    assert by_day(out, day(150))["above_200d"] is None and by_day(out, day(150))["n_200d"] == 0
    assert by_day(out, day(10))["up_30d"] is None


def test_correlation_with_bitcoin_is_one_for_a_copy_and_averages_the_listed():
    n = 200
    btc = walk(1, n)
    closes = {"btcusd": btc, **{p: {d: 2 * v for d, v in btc.items()} for p in ("ethusd", "solusd", "adausd", "xrpusd")},
              "ltcusd": walk(2, n)}
    listed = {p: D0 for p in closes}
    last = by_day(cb.compute(Inputs(closes, listed), None)["models.crypto_breadth_daily"], day(n - 1))
    independent = np.corrcoef(np.diff(np.log([closes["ltcusd"][day(i)] for i in range(n - 90, n)])),
                              np.diff(np.log([btc[day(i)] for i in range(n - 90, n)])))[0, 1]
    assert last["avg_corr_btc_90d"] == pytest.approx((4 + independent) / 5, abs=0.02)


def test_sector_index_is_the_plain_average_of_the_listed_members_changes():
    closes = {"ethusd": {day(0): 100.0, day(1): 110.0, day(2): 121.0},
              "solusd": {day(0): 10.0, day(1): 9.0, day(2): 9.0},
              "adausd": {day(0): 1.0, day(1): 1.0, day(2): 1.5},
              "btcusd": {day(0): 50.0, day(1): 50.0, day(2): 50.0}}
    listed = {"ethusd": D0, "solusd": D0, "adausd": D0, "btcusd": D0}
    rows = cb.compute(Inputs(closes, listed), None)["models.crypto_sector_index"]
    plat = [r for r in rows if r["sector"] == "platforms"]
    assert [r["day"] for r in plat] == [day(1), day(2)]                 # starts where 3 members have a change
    assert plat[0]["level"] == 100.0 and plat[0]["ret_1d"] is None
    assert plat[1]["ret_1d"] == pytest.approx((0.10 + 0.0 + 0.5) / 3)
    assert plat[1]["level"] == pytest.approx(100 * (1 + 0.6 / 3)) and plat[1]["members"] == 3
    assert not [r for r in rows if r["sector"] == "payments"]           # only one payments coin: no index
    every = [r for r in rows if r["sector"] == "all"]
    assert every[1]["ret_1d"] == pytest.approx((0.10 + 0.0 + 0.5 + 0.0) / 4)


def test_a_coin_counts_in_an_index_only_from_the_day_after_it_was_listed():
    closes = {p: {day(i): 100.0 + i * (k + 1) for i in range(5)} for k, p in enumerate(("ethusd", "solusd", "adausd"))}
    closes["adausd"][day(3)] = 1000.0                                     # a jump while not listed
    listed = {"ethusd": D0, "solusd": D0, "adausd": day(3)}
    rows = [r for r in cb.compute(Inputs(closes, listed, {"sector_min_members": 2}), None)["models.crypto_sector_index"]
            if r["sector"] == "platforms"]
    jump_day = by_day(rows, day(3))
    assert jump_day["members"] == 2                                       # listed on day 3 counts from day 4
    assert by_day(rows, day(4))["members"] == 3


def test_the_correlation_table_covers_the_most_traded_listed_coins_on_sundays():
    n = 120
    closes = {p: walk(k, n) for k, p in enumerate(("btcusd", "ethusd", "solusd", "adausd"))}
    closes["solusd"] = {d: 3 * v for d, v in closes["btcusd"].items()}
    listed = {"btcusd": D0, "ethusd": D0, "solusd": D0}                    # ada is never listed
    rows = cb.compute(Inputs(closes, listed, {"matrix_top_n": 3}), None)["models.crypto_correlation"]
    assert rows and all(r["day"].weekday() == 6 for r in rows)
    assert {r["day"] for r in rows} == {d for d in (day(i) for i in range(60, n)) if d.weekday() == 6}
    last = [r for r in rows if r["day"] == max(r["day"] for r in rows)]
    assert {(r["pair_a"], r["pair_b"]) for r in last} == {("btcusd", "ethusd"), ("btcusd", "solusd"), ("ethusd", "solusd")}
    assert next(r for r in last if r["pair_b"] == "solusd" and r["pair_a"] == "btcusd")["corr"] == pytest.approx(1.0)


def test_rows_never_change_when_later_days_arrive():
    n = 320
    closes = {p: walk(k, n) for k, p in enumerate(("btcusd", "ethusd", "solusd", "adausd", "xrpusd", "ltcusd"))}
    listed = {"btcusd": D0, "ethusd": D0, "solusd": day(20), "adausd": D0, "xrpusd": day(100), "ltcusd": D0}
    cut = day(250)
    before = cb.compute(Inputs(closes, listed), cut)
    after = cb.compute(Inputs(closes, listed), None)
    keys = {"models.crypto_breadth_daily": ["day"], "models.crypto_sector_index": ["sector", "day"],
            "models.crypto_correlation": ["day", "pair_a", "pair_b"]}
    for table, key in keys.items():
        early = {tuple(r[k] for k in key): r for r in before[table]}
        late = {tuple(r[k] for k in key): r for r in after[table] if r["day"] <= cut}
        assert early and early.keys() == late.keys(), table
        for k, row in early.items():
            for c, v in row.items():
                w = late[k][c]
                assert (v is None and w is None) or v == w or (isinstance(v, float) and math.isclose(v, w, rel_tol=1e-12)), (table, k, c)


@pytest.mark.db
def test_the_model_runs_on_the_database(conn, store):
    from conftest import run_models
    from data_platform.collectors.bitstamp.collector import store as store_candles
    from data_platform.core import assets, db

    now = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)
    fetch_id, sha = db.record_fetch(conn, store, source_id="bitstamp", method="GET", url="https://x/", params={},
                                    http_status=200, body=b"{}", content_type="application/json", fetched_at=now)
    rng = np.random.default_rng(3)
    candles = []
    for pair in ("btcusd", "ethusd", "solusd", "adausd", "xrpusd", "ltcusd"):
        px = 100 * np.exp(np.cumsum(rng.normal(0, 0.03, 260)))
        candles += [{"pair": pair, "day": day(i), "open": c, "high": c, "low": c, "close": float(c), "volume": 1e6}
                    for i, c in enumerate(px)]
    store_candles(conn, candles, fetch_id, sha, now)
    assets.sync(conn)
    conn.commit()
    run_models(conn, ["crypto_universe", "crypto_breadth"])
    last = conn.execute("select * from models.crypto_breadth_daily order by day desc limit 1").fetchone()
    assert last["coins"] == 6 and last["n_200d"] == 6 and 0 <= last["above_200d"] <= 1
    sectors = {r["sector"] for r in conn.execute("select distinct sector from models.crypto_sector_index")}
    assert sectors == {"all", "payments", "platforms"}
    assert conn.execute("select count(*) n from models.crypto_correlation").fetchone()["n"] > 0
