"""crypto_marketcap: ranks, shares, sectors (register first, then CoinMarketCap's tags), the link to a Bitstamp pair,
the totals and the sectors' sizes, checked by hand; rows never change when later days arrive; and the whole chain
(collector parser, store, model) on a database."""
from __future__ import annotations

import datetime as dt
import json

import pytest

from conftest import model_parameters, run_models
from data_platform.models.crypto_marketcap import compute as cm

P = model_parameters("crypto_marketcap")
D1, D2 = dt.date(2026, 12, 17), dt.date(2026, 12, 18)
REGISTER = [{"symbol": "btc", "sector": "payments", "kind": "coin"}, {"symbol": "eth", "sector": "platforms", "kind": "coin"},
            {"symbol": "usdt", "sector": "stablecoins", "kind": "stablecoin"}]


def coin(cid, symbol, cap, day=D2, tags=(), r24=0.01, r7=0.05, rank=None):
    return {"cmc_id": cid, "day": day, "symbol": symbol, "name": symbol.title(), "slug": symbol.lower(),
            "cmc_rank": rank or cid, "price": 1.0, "volume_24h": cap / 20, "market_cap": cap,
            "fully_diluted_market_cap": cap, "circulating_supply": cap, "total_supply": cap, "max_supply": None,
            "ret_24h": r24, "ret_7d": r7, "ret_30d": None, "tags": list(tags)}


class Inputs:
    def __init__(self, snapshot, candles=(), register=REGISTER):
        self.snapshot, self.candles, self.register, self.params = snapshot, list(candles), register, dict(P)

    def rows(self, dataset, columns="*", where="", params=(), order_by="", group_by=""):
        args = list(params)
        if dataset == "crypto.asset_register":
            return self.register
        if dataset == "crypto.market_snapshot":
            as_of = args[0] if args else None
            return sorted([r for r in self.snapshot if as_of is None or r["day"] <= as_of],
                          key=lambda r: (r["day"], r["cmc_rank"], r["cmc_id"]))
        if dataset == "crypto.ohlc_daily":
            lo = args[0]
            hi = args[1] if len(args) > 1 else None
            return [{"pair": p, "day": d} for p, d in self.candles if d >= lo and (hi is None or d <= hi)]
        raise AssertionError(dataset)


def run(snapshot, candles=(), as_of=None):
    return cm.compute(Inputs(snapshot, candles), as_of)


def test_ranks_shares_and_totals_by_hand():
    out = run([coin(1, "BTC", 600.0), coin(1027, "ETH", 200.0), coin(825, "USDT", 100.0, rank=3),
               coin(74, "DOGE", 100.0, tags=["memes"], rank=4), coin(9999, "NOCAP", 0.0, rank=5)])
    rows = {r["symbol"]: r for r in out["models.crypto_marketcap_daily"]}
    assert [rows[s]["rank"] for s in ("BTC", "ETH", "USDT", "DOGE", "NOCAP")] == [1, 2, 3, 4, 5]
    assert rows["BTC"]["share"] == pytest.approx(0.6) and rows["DOGE"]["share"] == pytest.approx(0.1)
    (t,) = out["models.crypto_market_totals"]
    assert t["coins"] == 4 and t["total_market_cap"] == 1000.0           # the coin without a market cap is not counted
    assert t["btc_share"] == pytest.approx(0.6) and t["eth_share"] == pytest.approx(0.2)
    assert t["stablecoin_share"] == pytest.approx(0.1) and t["top10_share"] == pytest.approx(1.0)


def test_sector_from_the_register_first_then_from_tags():
    out = run([coin(1, "BTC", 100.0, tags=["memes"]),                    # the register wins over any tag
               coin(5, "XYZ", 50.0, tags=["smart-contracts", "memes"]),   # memes come before platforms
               coin(6, "GLD", 40.0, tags=["tokenized-gold"]),
               coin(7, "NEWUSD", 30.0, tags=["stablecoin", "defi"]),
               coin(8, "PLAIN", 20.0),
               coin(9, "BTC", 10.0, tags=["defi"])])                      # a second coin with bitcoin's ticker
    rows = {(r["symbol"], r["cmc_id"]): r for r in out["models.crypto_marketcap_daily"]}
    assert (rows[("BTC", 1)]["sector"], rows[("BTC", 1)]["kind"]) == ("payments", "coin")
    assert rows[("XYZ", 5)]["sector"] == "meme"
    assert (rows[("GLD", 6)]["sector"], rows[("GLD", 6)]["kind"]) == ("rwa", "pegged")
    assert (rows[("NEWUSD", 7)]["sector"], rows[("NEWUSD", 7)]["kind"]) == ("stablecoins", "stablecoin")
    assert rows[("PLAIN", 8)]["sector"] == "other"
    assert rows[("BTC", 9)]["sector"] == "defi"                           # not bitcoin: its own tags decide


def test_the_link_to_a_bitstamp_pair_needs_a_recent_candle_and_the_larger_coin():
    candles = [("btcusd", D2 - dt.timedelta(days=1)), ("pepeusd", D2 - dt.timedelta(days=30))]
    out = run([coin(1, "BTC", 100.0), coin(9, "BTC", 1.0), coin(24478, "PEPE", 5.0)], candles)
    pairs = {r["cmc_id"]: r["pair"] for r in out["models.crypto_marketcap_daily"]}
    assert pairs == {1: "btcusd", 9: None, 24478: None}                  # PEPE's last candle is a month old


def test_sector_sizes_and_their_weighted_changes():
    out = run([coin(1, "BTC", 300.0, r24=0.02), coin(1027, "ETH", 100.0, r24=0.0),
               coin(5, "AAA", 50.0, tags=["layer-1"], r24=-0.04)])
    s = {r["sector"]: r for r in out["models.crypto_sector_caps"]}
    assert s["platforms"]["coins"] == 2 and s["platforms"]["market_cap"] == 150.0
    assert s["platforms"]["share"] == pytest.approx(150 / 450)
    assert s["platforms"]["ret_24h"] == pytest.approx((100 * 0.0 + 50 * -0.04) / 150)


def test_each_day_uses_its_own_snapshot_only():
    snap = [coin(1, "BTC", 100.0, day=D1), coin(1027, "ETH", 50.0, day=D1),
            coin(1, "BTC", 120.0, day=D2), coin(1027, "ETH", 80.0, day=D2)]
    before, after = run(snap, as_of=D1), run(snap)
    for table, key in (("models.crypto_marketcap_daily", ("cmc_id", "day")), ("models.crypto_market_totals", ("day",)),
                       ("models.crypto_sector_caps", ("day", "sector"))):
        early = {tuple(r[k] for k in key): r for r in before[table]}
        late = {tuple(r[k] for k in key): r for r in after[table] if r["day"] <= D1}
        assert early == late and early, table


def test_the_parser_reads_a_listing_and_refuses_errors():
    from data_platform.collectors.coinmarketcap import parse

    doc = {"status": {"timestamp": "2026-12-18T00:20:01.123Z", "error_code": 0, "error_message": None, "credit_count": 5},
           "data": [{"id": 1, "name": "Bitcoin", "symbol": "BTC", "slug": "bitcoin", "cmc_rank": 1, "circulating_supply": 19.9e6,
                     "total_supply": 19.9e6, "max_supply": 21e6, "tags": ["mineable", "pow"], "date_added": "2010-07-13T00:00:00.000Z",
                     "quote": {"USD": {"price": 90000.5, "volume_24h": 3e10, "market_cap": 1.79e12, "fully_diluted_market_cap": 1.89e12,
                                       "percent_change_24h": 1.5, "percent_change_7d": -3.0, "percent_change_30d": None,
                                       "last_updated": "2026-12-18T00:19:00.000Z"}}}]}
    at, rows = parse.parse_listings(json.dumps(doc).encode())
    assert at == dt.datetime(2026, 12, 18, 0, 20, 1, 123000, tzinfo=dt.timezone.utc)
    assert rows[0]["ret_24h"] == pytest.approx(0.015) and rows[0]["ret_30d"] is None and rows[0]["max_supply"] == 21e6
    assert rows[0]["date_added"] == dt.date(2010, 7, 13) and rows[0]["tags"] == ["mineable", "pow"]
    bad = dict(doc, status={"timestamp": "2026-12-18T00:20:01Z", "error_code": 1002, "error_message": "API key missing."})
    with pytest.raises(parse.CoinMarketCapFormatError, match="1002: API key missing"):
        parse.parse_listings(json.dumps(bad).encode())
    neg = json.loads(json.dumps(doc))
    neg["data"][0]["quote"]["USD"]["price"] = 0
    with pytest.raises(parse.CoinMarketCapFormatError, match="price"):
        parse.parse_listings(json.dumps(neg).encode())
    twice = dict(doc, data=doc["data"] * 2)
    with pytest.raises(parse.CoinMarketCapFormatError, match="repeated id"):
        parse.parse_listings(json.dumps(twice).encode())


@pytest.mark.db
def test_the_collector_keeps_the_key_out_of_the_archive_and_the_model_runs(conn, store, monkeypatch):
    from data_platform.collectors.coinmarketcap import collector as cc
    from data_platform.core import assets
    from data_platform.core.collector import Context
    from data_platform.core.http import Response

    now = dt.datetime(2026, 12, 18, 0, 25, tzinfo=dt.timezone.utc)
    body = json.dumps({"status": {"timestamp": "2026-12-18T00:20:00Z", "error_code": 0},
                       "data": [{"id": 1, "name": "Bitcoin", "symbol": "BTC", "slug": "bitcoin", "cmc_rank": 1,
                                 "circulating_supply": 10.0, "tags": [], "quote": {"USD": {"price": 2.0, "market_cap": 20.0}}},
                                {"id": 1027, "name": "Ethereum", "symbol": "ETH", "slug": "ethereum", "cmc_rank": 2,
                                 "circulating_supply": 5.0, "tags": [], "quote": {"USD": {"price": 1.0, "market_cap": 5.0}}}]}).encode()

    class FakeCMC:
        def __init__(self):
            self.headers = []

        def request(self, method, url, params=None, headers=None):
            self.headers.append(headers)
            return Response(method, url, params, 200, body, "application/json", now)

    monkeypatch.setenv(cc.KEY_ENV, "test-key-not-real")
    http = FakeCMC()
    collector = cc.CoinMarketCapCollector(Context(conn, store, http, None, now))
    assert collector.collect().rows_added == 2
    conn.commit()
    assert http.headers[0]["X-CMC_PRO_API_KEY"] == "test-key-not-real"
    archived = conn.execute("select params::text p from ops.raw_fetches where source_id = 'coinmarketcap_basic'").fetchone()["p"]
    assert "test-key" not in archived                                   # the key was sent, never stored
    again = cc.CoinMarketCapCollector(Context(conn, store, http, None, now)).collect()
    assert not again.new_data and len(http.headers) == 1                # one snapshot a day: no second request
    assets.sync(conn)
    conn.commit()
    run_models(conn, ["crypto_marketcap"])
    t = conn.execute("select * from models.crypto_market_totals").fetchone()
    assert t["total_market_cap"] == 25.0 and t["btc_share"] == pytest.approx(0.8)
