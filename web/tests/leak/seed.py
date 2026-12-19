"""Seed a throwaway database for the tier-leak tests (web/tests/leak). Run from the repository root:

    TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:5432/postgres uv run python web/tests/leak/seed.py

Creates (or recreates) the database `cgp_leak` (or $LEAK_DB_NAME), applies every migration, and writes a small,
consistent set of model outputs in which certain values are MARKERS: numbers that appear nowhere else, so the tests
can tell exactly which model's data reached a page, an API response or an e-mail. Dates are UTC days, as on the site:
NEW (yesterday), OLD (seven days ago, the last day the crypto cycle model's 7-day free preview may show) and MID (six
days ago, inside that delay, which a preview must never show). Rows under a reference version, and an unpublished
statistic, must never be shown to anyone.

Prints the database URL the web app should use (as the read-only web_reader role).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote

import psycopg
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from data_platform.core import db  # noqa: E402
from data_platform.models.framework import write_table  # noqa: E402
from data_platform.models.registry import load_all  # noqa: E402

TODAY = dt.datetime.now(dt.timezone.utc).date()      # the site's day (web/lib/time.ts: UTC)
NEW = TODAY - dt.timedelta(days=1)
OLD = TODAY - dt.timedelta(days=7)    # the crypto cycle preview's last visible day (delay 7 days)
MID = TODAY - dt.timedelta(days=6)    # inside that delay: never visible to a free visitor
MARKERS = Path(__file__).with_name("markers.json")
DB_NAME = os.environ.get("LEAK_DB_NAME", "cgp_leak")   # another name lets two checkouts test at once


def seed(conn) -> dict:
    manifests = load_all()
    current = {name: m.current.method_version for name, m in manifests.items()}
    run_id = conn.execute("insert into models.runs (model, method_version, code_version) values ('seed', '0', 'leak') "
                          "returning run_id").fetchone()["run_id"]

    def put(model: str, table: str, rows: list[dict], version: str | None = None):
        write_table(conn, table, rows, method_version=version or current[model], run_id=run_id, model=model)

    # Crypto: prices (free), cycles (Plus, a 7-day free preview), trend bands (Pro).
    def market(day, close):
        return {"day": day, "close": close, "ret_1d": 0.01, "ret_7d": 0.02, "ret_30d": 0.03, "ret_1y": 0.04,
                "ath_close": 150000.0, "ath_day": "2025-10-06", "drawdown": close / 150000.0 - 1, "days_since_ath": 300,
                "vol_30d": 0.4, "vol_90d": 0.5}
    put("crypto_market", "models.crypto_market_daily", [
        {"pair": "btcusd", **market(d, c)} for d, c in ((OLD, 66666.21), (MID, 67676.21), (NEW, 77777.31))] + [
        {"pair": "ethusd", **market(d, c)} for d, c in ((OLD, 2222.41), (NEW, 2323.41))] + [
        {"pair": "ethbtc", **market(d, c)} for d, c in ((OLD, 0.031113), (NEW, 0.032223))] + [
        {"pair": "solusd", **market(d, c)} for d, c in ((OLD, 141.51), (NEW, 151.61))])
    # The coin universe (free): which coins are listed, their rank by trading and the chart library's coverage.
    # SOL's 30-day median dollar volume is the marker; SOL is listed but not (yet) in deep coverage.
    def universe(pair, day, rank, med, deep):
        return {"pair": pair, "day": day, "close": 1.0, "dollar_volume": med, "med_dollar_volume_30d": med,
                "active_days_30d": 30, "history_days": 900, "eligible": True, "reason": None, "liquidity_rank": rank,
                "deep": deep, "deep_since": "2022-08-31" if deep else None}
    put("crypto_universe", "models.crypto_universe_daily", [
        universe(pair, d, rank, med, deep) for d in (OLD, NEW)
        for pair, rank, med, deep in (("btcusd", 1, 9.0e8, True), ("ethusd", 2, 3.0e8, True), ("solusd", 3, 81234567.0, False))])
    # Coin events (free): SOL's record close on the newest day is the marker; a regulator's release names SOL.
    put("crypto_events", "models.crypto_events", [
        {"pair": "solusd", "day": NEW, "kind": "record_close", "value": 168787.87, "detail": None},
        {"pair": "btcusd", "day": OLD, "kind": "big_rise", "value": 0.0912, "detail": None}])
    put("crypto_events", "models.crypto_regulator_news", [
        {"agency": "sec", "guid": "2026-999", "day": NEW, "title": "Release about Solana", "link": "https://www.sec.gov/newsroom/press-releases/2026-999",
         "pairs": ["solusd"]}])
    # How widely the coins move together (Charts, a week late for free): the number of listed coins is the marker.
    def breadth(day, coins):
        return {"day": day, "coins": coins, "above_50d": 0.5, "n_50d": coins, "above_200d": 0.25, "n_200d": coins,
                "up_30d": 0.5, "n_up_30d": coins, "ahead_btc_90d": 0.125, "n_ahead_btc_90d": coins - 1,
                "avg_corr_btc_90d": 0.625}
    put("crypto_breadth", "models.crypto_breadth_daily", [breadth(OLD, 4979), breadth(NEW, 4987)])
    put("crypto_breadth", "models.crypto_sector_index", [
        {"sector": s, "day": d, "level": 100.0 if d == OLD else 120.0, "members": 3, "ret_1d": None if d == OLD else 0.2}
        for s in ("all", "platforms") for d in (OLD, NEW)])
    put("crypto_breadth", "models.crypto_correlation", [
        {"day": d, "pair_a": "btcusd", "pair_b": "ethusd", "corr": 0.75} for d in (OLD, NEW)])
    # US macro figures (Charts, a week late for free): net liquidity is the marker.
    put("us_macro", "models.macro_series", [
        {"series": k, "day": d, "value": v} for d, net, ten in ((OLD, 5.60e12, 4.05), (NEW, 5678901000000.0, 4.15))
        for k, v in (("net_liquidity", net), ("fed_total_assets", 6.6e12), ("tga_wednesday", 0.8e12),
                     ("fed_reverse_repos", 0.12e12), ("ust_10y", ten), ("ust_2y", 3.5), ("ust_3m", 3.9),
                     ("spread_10y_2y", ten - 3.5), ("cpi_yoy", 2.75), ("core_cpi_yoy", 3.0), ("unemployment", 4.25))])
    # The whole market by size (free, from CoinMarketCap): the day's total is the marker.
    put("crypto_marketcap", "models.crypto_market_totals", [
        {"day": d, "coins": 1000, "total_market_cap": cap, "total_volume_24h": 1.0e11, "btc_share": 0.58,
         "eth_share": 0.12, "stablecoin_share": 0.08, "top10_share": 0.85}
        for d, cap in ((OLD, 3.1e12), (NEW, 3210987654321.0))])
    put("crypto_marketcap", "models.crypto_sector_caps", [
        {"day": NEW, "sector": "payments", "coins": 12, "market_cap": 2.0e12, "share": 0.62, "ret_24h": 0.01, "ret_7d": 0.02}])
    put("crypto_marketcap", "models.crypto_marketcap_daily", [
        {"cmc_id": 1, "day": NEW, "rank": 1, "symbol": "BTC", "name": "Bitcoin", "sector": "payments", "kind": "coin",
         "price": 77700.0, "market_cap": 1.55e12, "share": 0.58, "fully_diluted_market_cap": 1.63e12, "volume_24h": 3.0e10,
         "circulating_supply": 19.9e6, "max_supply": 21e6, "ret_24h": 0.01, "ret_7d": 0.02, "ret_30d": 0.03, "pair": "btcusd"},
        {"cmc_id": 5426, "day": NEW, "rank": 2, "symbol": "SOL", "name": "Solana", "sector": "platforms", "kind": "coin",
         "price": 151.0, "market_cap": 8.1e10, "share": 0.025, "fully_diluted_market_cap": 9.0e10, "volume_24h": 4.0e9,
         "circulating_supply": 5.4e8, "max_supply": None, "ret_24h": 0.01, "ret_7d": 0.02, "ret_30d": 0.03, "pair": "solusd"}])
    put("crypto_cycle", "models.crypto_cycle_daily", [
        {"pair": "btcusd", "day": d, "close": c, "sma_50": 70000.0, "sma_200": 71000.0, "mayer": 1.1, "sma_200w": w,
         "sma_200w_chg_4w": 0.02, "sma_20w": 72000.0, "ema_21w": 73000.0, "dist_20w": 0.05, "last_halving": "2024-04-20",
         "days_since_halving": 900, "roi_since_halving": 0.2, "ret_mtd": 0.01}
        for d, c, w in ((OLD, 66666.21, 33333.19), (MID, 67676.21, 44444.13), (NEW, 77777.31, 55555.17))])
    put("crypto_cycle", "models.crypto_cycle_anchor", [
        {"pair": "btcusd", "day": d, "kind": "halving", "epoch": 4, "anchor_day": "2024-04-20", "anchor_close": a,
         "roi": 0.1, "days_since": 900, "provisional": False}
        for d, a in ((OLD, 61616.11), (MID, 62626.11), (NEW, 63636.11))])
    put("crypto_trend_bands", "models.crypto_trend_band", [
        {"pair": "btcusd", "day": d, "fit": fit, "intercept": -16.2, "slope": 5.6, "n_obs": 5000, "resid_sd": 0.28,
         "close": 77777.31, "fitted": f, "lower_1": f / 2, "upper_1": f * 2, "lower_2": f / 4, "upper_2": f * 4,
         "position": 0.4}
        for d, f in ((OLD, 98765.43), (NEW, 123456.78)) for fit in ("power_law", "log_regression")])

    put("crypto_charts", "models.crypto_charts_series", [
        {"pair": "btcusd", "series": "sma_350", "day": d, "value": v} for d, v in ((OLD, 43434.19), (NEW, 45454.21))] + [
        {"pair": "btcusd", "series": k, "day": NEW, "value": v}
        for k, v in (("rsi_14d", 52.5), ("rsi_14w", 57.25), ("sharpe_365d", 0.8125), ("sortino_365d", 1.0625),
                     ("roi_730d", 0.25), ("roi_1460d", 2.5), ("macd", 120.5), ("macd_signal", 100.25), ("macd_hist", 20.25))])

    put("btc_network", "models.btc_network_series", [
        {"series": "supply", "day": d, "value": v} for d, v in ((OLD, 19911111.5), (NEW, 19912345.67))] + [
        {"series": k, "day": NEW, "value": v}
        for k, v in (("issuance", 450.0), ("inflation_365d", 0.0083), ("blocks_to_halving", 75125.0), ("height", 974875.0),
                     ("days_to_halving", 521.7), ("hash_rate_7d", 1050.5), ("difficulty", 1.5e14))])

    # A reference version beside the current one, and an unpublished statistic: shown to nobody.
    put("crypto_market", "models.crypto_market_daily", [{"pair": "btcusd", **market(NEW, 97979.79)}], version="0.9.0")
    put("crypto_cycle", "models.crypto_cycle_daily", [
        {"pair": "btcusd", "day": NEW, "close": 77777.31, "mayer": 1.1, "sma_200w": 96969.69}], version="0.9.0")
    put("crypto_cycle", "models.model_stats", [{"stat_key": "example_unpublished_stat", "value": 31.4159, "n": 99}])
    conn.commit()

    # What each model's data looks like in an API response (raw) and on a page (formatted, as lib/format.ts does).
    return {
        "today": TODAY.isoformat(), "new": NEW.isoformat(), "old": OLD.isoformat(), "mid": MID.isoformat(),
        # history beyond a model's recent window (config/entitlements.yaml); no current model has one
        "recent_window": {},
        "models": {
            "crypto_market": {"new": {"api": ["77777.31"], "page": ["$77,777.31"]}, "old": {"api": [], "page": []}},
            "crypto_universe": {"new": {"api": ["81234567"], "page": ["$81.2M"]}, "old": {"api": [], "page": []}},
            "crypto_breadth": {"new": {"api": ["4987"], "page": ["4,987"]}, "old": {"api": ["4979"], "page": ["4,979"]}},
            "us_macro": {"new": {"api": ["5678901000000"], "page": ["$5.68T"]}, "old": {"api": ["5600000000000"], "page": ["$5.60T"]}},
            "crypto_events": {"new": {"api": ["168787.87"], "page": ["$168,787.87"]}, "old": {"api": [], "page": []}},
            "crypto_marketcap": {"new": {"api": ["3210987654321"], "page": ["$3.21T"]}, "old": {"api": [], "page": []}},
            "crypto_cycle": {"new": {"api": ["55555.17", "63636.11"], "page": ["$55,555.17"]},
                             "mid": {"api": ["44444.13", "62626.11"], "page": ["$44,444.13"]},
                             "old": {"api": ["33333.19", "61616.11"], "page": ["$33,333.19"]}},
            "crypto_trend_bands": {"new": {"api": ["123456.78"], "page": ["$123,456.78"]},
                                  "old": {"api": ["98765.43"], "page": ["$98,765.43"]}},
            "btc_network": {"new": {"api": ["19912345.67"], "page": ["19,912,346"]},
                            "old": {"api": ["19911111.5"], "page": ["19,911,112"]}},
            "crypto_charts": {"new": {"api": ["45454.21"], "page": ["$45,454.21"]},
                              "old": {"api": ["43434.19"], "page": ["$43,434.19"]}},
        },
        # bitcoin's own page (formatted as that page shows it): each part only to the tiers that include it
        "crypto_page": {"crypto_market": {"new": ["$77,777.31"], "old": []},
                        "crypto_cycle": {"new": ["$55,555.17", "$63,636.11"], "mid": ["$44,444.13", "$62,626.11"],
                                         "old": ["$33,333.19", "$61,616.11"]},
                        "crypto_trend_bands": {"new": ["$123,456.78"], "old": ["$98,765.43"]}},
        # the weekly e-mail (as /email/crypto shows it): each tier's figures, and no delayed preview in an e-mail.
        # The first value is the one a subscriber with the tier sees; the rest must never appear.
        "email": {"crypto_market": ["$77,777.31"],
                  "crypto_universe": ["$81.2M"],
                  "crypto_marketcap": ["$3.21T"],
                  "crypto_events": ["$168,787.87"],
                  "crypto_breadth": ["4,987", "4,979"],
                  "us_macro": ["$5.68T", "$5.60T"],
                  "crypto_cycle": ["$55,555.17", "$44,444.13", "$33,333.19"],
                  "crypto_trend_bands": ["$123,456.78", "$98,765.43"],
                  "crypto_charts": ["$45,454.21", "$43,434.19"],
                  "btc_network": ["19,912,346", "19,911,112"]},
        # reference versions and unpublished statistics: never shown to anyone, raw or formatted
        "never": ["97979.79", "$97,979.79", "96969.69", "$96,969.69", "31.4159", "31.42"],
    }


def main() -> int:
    admin = os.environ["TEST_DATABASE_URL"]
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute(f'drop database if exists "{DB_NAME}" with (force)')
        c.execute(f'create database "{DB_NAME}"')
    url = psycopg.conninfo.make_conninfo(admin, dbname=DB_NAME)
    conn = psycopg.connect(url, row_factory=dict_row)
    db.migrate(conn)
    conn.execute("alter role web_reader with login")
    password = os.environ.get("WEB_READER_PASSWORD")
    if password:
        conn.execute(psycopg.sql.SQL("alter role web_reader with password {}").format(psycopg.sql.Literal(password)))
    markers = seed(conn)
    MARKERS.write_text(json.dumps(markers, indent=2) + "\n")
    parts = psycopg.conninfo.conninfo_to_dict(url)
    secret = f":{quote(password, safe='')}" if password else ""
    print(f"postgresql://web_reader{secret}@{parts.get('host', 'localhost')}:{parts.get('port', 5432)}/{DB_NAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
