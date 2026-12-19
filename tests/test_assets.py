"""The coin register (config/crypto_assets.yaml): it is valid, a pair splits into its coin and quote, a coin the
register does not name still has a name and a sector, and the copy the models read matches the file."""
from __future__ import annotations

import pytest

from data_platform.core import assets


def test_the_register_is_valid_and_names_the_core_coins():
    reg = assets.load()
    from data_platform.collectors.bitstamp import parse

    for pair in parse.CORE_PAIRS:
        base, _ = assets.split_pair(pair)
        assert base in reg.assets, pair
    assert reg.get("btc").sector == "payments" and reg.get("usdc").kind == "stablecoin"
    assert reg.get("zzz").name == "ZZZ" and reg.get("zzz").sector == "other"    # unknown: its ticker, in "other"


@pytest.mark.parametrize("pair, expected", [("btcusd", ("btc", "usd")), ("1inchusd", ("1inch", "usd")),
                                            ("ethbtc", ("eth", "btc")), ("usdcusd", ("usdc", "usd")),
                                            ("btcusdt", ("btc", "usdt")), ("eurusd", ("eur", "usd"))])
def test_a_pair_splits_into_coin_and_quote(pair, expected):
    assert assets.split_pair(pair) == expected


def test_a_bad_register_is_refused(tmp_path):
    path = tmp_path / "r.yaml"
    path.write_text("sectors: [payments, other]\nassets:\n  btc: {name: Bitcoin, sector: nowhere}\n")
    with pytest.raises(ValueError, match="unknown sector"):
        assets.load(path)
    path.write_text("sectors: [payments, stablecoins, other]\nassets:\n  usdc: {name: USD Coin, sector: payments, kind: stablecoin}\n")
    with pytest.raises(ValueError, match="stablecoin belongs"):
        assets.load(path)


@pytest.mark.db
def test_the_models_copy_matches_the_file(conn):
    n = assets.sync(conn)
    rows = {r["symbol"]: r for r in conn.execute("select * from crypto.asset_register")}
    assert len(rows) == n == len(assets.load().assets)
    assert rows["sol"]["sector"] == "platforms"
    assert assets.sync(conn) == n                     # replaced whole, never duplicated
