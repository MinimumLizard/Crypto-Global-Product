"""Bitstamp collector: parsers against real responses recorded on 2026-10-18 (tests/fixtures/bitstamp, a few
candles each), and the collector against a fake API that answers the way Bitstamp's does (no network).

trading-pairs-info_constructed.json is written by hand in the documented format of Bitstamp's list of pairs (this
session's network could not reach Bitstamp on 2026-12-19), with a mix of pairs that exercises every rule."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import psycopg
import pytest

from data_platform.collectors.bitstamp import collector as bs
from data_platform.collectors.bitstamp import parse
from data_platform.core.collector import Context
from data_platform.core.http import Response

FIX = Path(__file__).parent / "fixtures" / "bitstamp"
UTC = dt.timezone.utc


def body(name: str) -> bytes:
    return (FIX / name).read_bytes()


# --- parsers ----------------------------------------------------------------------------------------------------

def test_the_first_candles_of_bitstamp_history():
    rows = parse.parse_ohlc(body("btcusd_2011-09-14.json"), "btcusd")
    assert [r["day"] for r in rows] == [dt.date(2011, 9, 14), dt.date(2011, 9, 15), dt.date(2011, 9, 16)]
    assert rows[0] == {"pair": "btcusd", "day": dt.date(2011, 9, 14), "open": 5.58, "high": 5.72, "low": 5.52,
                       "close": 5.53, "volume": 61.14598362}


def test_a_window_starting_before_a_listing_holds_only_the_listed_days():
    rows = parse.parse_ohlc(body("ethusd_2017-08-10_limit10.json"), "ethusd")
    assert rows[0]["day"] == dt.date(2017, 8, 16) and len(rows) == 4     # asked from 08-10: a window, not a count


def test_the_unfinished_day_is_never_kept():
    recorded_at = dt.datetime(2026, 10, 18, 7, 53, tzinfo=UTC)            # when the fixture was fetched
    rows = parse.parse_ohlc(body("btcusd_2026-10-16_with_current.json"), "btcusd")
    assert rows[-1]["day"] == dt.date(2026, 10, 18)                      # Bitstamp serves the current day too
    assert [r["day"] for r in parse.complete(rows, recorded_at)] == [dt.date(2026, 10, 16), dt.date(2026, 10, 17)]


def test_a_day_is_final_ten_minutes_after_midnight_utc():
    assert parse.last_complete_day(dt.datetime(2026, 10, 18, 0, 9, tzinfo=UTC)) == dt.date(2026, 10, 16)
    assert parse.last_complete_day(dt.datetime(2026, 10, 18, 0, 10, tzinfo=UTC)) == dt.date(2026, 10, 17)
    utc_plus_0530 = dt.timezone(dt.timedelta(hours=5, minutes=30))     # any time zone: the UTC day decides
    assert parse.last_complete_day(dt.datetime(2026, 10, 18, 5, 45, tzinfo=utc_plus_0530)) == dt.date(2026, 10, 17)


def _doc(pair="BTC/USD", **candle):
    c = {"timestamp": "1315958400", "open": "5.58", "high": "5.72", "low": "5.52", "close": "5.53", "volume": "1"}
    c.update(candle)
    return json.dumps({"data": {"pair": pair, "ohlc": [c]}}).encode()


@pytest.mark.parametrize("doc, message", [
    (_doc(pair="ETH/USD"), "is for 'ETH/USD'"),
    (_doc(high="5.50"), "inconsistent candle"),
    (_doc(low="0"), "inconsistent candle"),
    (_doc(close="n/a"), "not a number"),
    (_doc(close="NaN"), "close is 'NaN'"),
    (_doc(volume="-1"), "negative volume"),
    (_doc(timestamp="1315958401"), "not the start of a UTC day"),
    (b'{"code": "400.002", "errors": [{"message": "Invalid pair"}]}', "no data.ohlc"),
    (b"<html>Just a moment...</html>", "not JSON"),
])
def test_anything_unexpected_is_refused_with_a_reason(doc, message):
    with pytest.raises(parse.BitstampFormatError, match=message):
        parse.parse_ohlc(doc, "btcusd")


def test_candles_must_be_in_order_and_the_pair_must_be_known():
    two = json.dumps({"data": {"pair": "BTC/USD", "ohlc": [
        {"timestamp": "1316044800", "open": "1", "high": "1", "low": "1", "close": "1", "volume": "1"},
        {"timestamp": "1315958400", "open": "1", "high": "1", "low": "1", "close": "1", "volume": "1"}]}}).encode()
    with pytest.raises(parse.BitstampFormatError, match="out of order"):
        parse.parse_ohlc(two, "btcusd")
    with pytest.raises(parse.BitstampFormatError, match="is for 'BTC/USD', not 'XYZ/USD'"):
        parse.parse_ohlc(_doc(), "xyzusd")
    with pytest.raises(parse.BitstampFormatError, match="not a pair the collector understands"):
        parse.parse_ohlc(_doc(), "btcjpy")
    assert parse.parse_ohlc(_doc(pair="1INCH/USD"), "1inchusd", "1INCH/USD")[0]["pair"] == "1inchusd"


# --- the list of pairs ------------------------------------------------------------------------------------------

def test_every_listed_pair_is_read_and_checked():
    listing = parse.parse_pairs_info(body("trading-pairs-info_constructed.json"))
    by = {p["pair"]: p for p in listing}
    assert len(listing) == 19
    assert by["btcusd"] == {"pair": "btcusd", "name": "BTC/USD", "base": "btc", "quote": "usd", "trading": True,
                            "description": "Bitcoin / U.S. dollar"}
    assert by["1inchusd"]["base"] == "1inch" and not by["fttusd"]["trading"]


def test_which_pairs_are_collected():
    from data_platform.core import assets

    listing = parse.parse_pairs_info(body("trading-pairs-info_constructed.json"))
    chosen, problems = parse.select_pairs(listing, assets.register())
    names = [p["pair"] for p in chosen]
    assert names[:11] == list(parse.CORE_PAIRS)                  # the core pairs first, in their order
    assert names[11:] == ["1inchusd", "pepeusd", "usdcusd", "zzzusd"]   # then every other dollar pair, A to Z
    # never: a pair in euros (the same coin again), a government currency, a pair whose trading is switched off
    assert not {"btceur", "eurusd", "gbpusd", "fttusd"} & set(names)
    assert problems == []


def test_a_core_pair_that_leaves_the_list_or_stops_trading_is_a_problem():
    from data_platform.core import assets

    listing = parse.parse_pairs_info(body("trading-pairs-info_constructed.json"))
    listing = [p for p in listing if p["pair"] != "dotusd"]
    listing = [dict(p, trading=False) if p["pair"] == "solusd" else p for p in listing]
    chosen, problems = parse.select_pairs(listing, assets.register())
    assert problems == ["solusd is listed with trading disabled", "dotusd is no longer in Bitstamp's list of pairs"]
    assert "solusd" not in [p["pair"] for p in chosen]


@pytest.mark.parametrize("doc, message", [
    (b"[]", "non-empty list"),
    (b'{"error": "x"}', "non-empty list"),
    (b'[{"name": "BTC-USD", "url_symbol": "btcusd", "trading": "Enabled"}]', "unexpected pair"),
    (b'[{"name": "BTC/USD", "url_symbol": "btceur", "trading": "Enabled"}]', "not 'BTC/USD' in lower case"),
    (b'[{"name": "BTC/USD", "url_symbol": "btcusd", "trading": "On"}]', "has trading 'On'"),
    (b'[{"name": "BTC/USD", "url_symbol": "btcusd", "trading": "Enabled"},'
     b' {"name": "BTC/USD", "url_symbol": "btcusd", "trading": "Enabled"}]', "listed twice"),
    (b"<html>Just a moment...</html>", "not JSON"),
])
def test_an_unexpected_list_of_pairs_is_refused(doc, message):
    with pytest.raises(parse.BitstampFormatError, match=message):
        parse.parse_pairs_info(doc)


# --- the collector, against a fake API ---------------------------------------------------------------------------

class FakeBitstamp:
    """Answers like Bitstamp: the candles in [start, start + limit days), including the unfinished current day."""

    def __init__(self, listed: dict[str, dt.date], now: dt.datetime, silent: set[str] = frozenset(),
                 disabled: set[str] = frozenset(), delisted: set[str] = frozenset()):
        self.listed, self.now, self.silent = listed, now, silent
        self.disabled, self.delisted = disabled, delisted
        self.calls: list[tuple[str, dt.date]] = []
        self.list_calls = 0

    def pairs_info(self) -> bytes:
        out = []
        for p in json.loads(body("trading-pairs-info_constructed.json")):
            if p["url_symbol"] in self.delisted:
                continue
            if p["url_symbol"] in self.disabled:
                p = dict(p, trading="Disabled")
            out.append(p)
        return json.dumps(out).encode()

    def close(self, pair: str, day: dt.date) -> float:
        return 100.0 + (day - dt.date(2026, 1, 1)).days + (1000 if pair == "ethusd" else 0)

    def request(self, method, url, params=None):
        if url == bs.PAIRS_API:
            self.list_calls += 1
            return Response(method, url, params, 200, self.pairs_info(), "application/json", self.now)
        pair = url.rstrip("/").rsplit("/", 1)[-1]
        start = dt.datetime.fromtimestamp(params["start"], UTC).date()
        self.calls.append((pair, start))
        today = self.now.date()
        candles = []
        for k in range(params["limit"]):
            day = start + dt.timedelta(days=k)
            if day > today or day < self.listed.get(pair, dt.date(2100, 1, 1)) or pair in self.silent:
                continue
            c = self.close(pair, day)
            candles.append({"timestamp": str(parse.unix(day)), "open": str(c), "high": str(c + 1), "low": str(c - 1),
                            "close": str(c), "volume": "2.5"})
        doc = {"data": {"pair": parse.default_name(pair), "ohlc": candles}}
        return Response(method, url, params, 200, json.dumps(doc).encode(), "application/json", self.now)


@pytest.fixture
def small_history(monkeypatch):
    """Two pairs, history from 2026-09-01, ten-day windows: every path of the collector in a few requests."""
    monkeypatch.setattr(bs, "HISTORY_START", dt.date(2026, 9, 1))
    monkeypatch.setattr(bs, "WINDOW_DAYS", 10)
    monkeypatch.setattr(bs.BitstampCollector, "only", ("btcusd", "ethusd"))
    return {"btcusd": dt.date(2026, 9, 1), "ethusd": dt.date(2026, 9, 25)}     # ETH "listed" later


def run(conn, store, http):
    collector = bs.BitstampCollector(Context(conn, store, http, None, http.now))
    result = collector.collect()
    conn.commit()
    return result


def stored(conn, pair):
    return conn.execute("select day, close, volume from crypto.ohlc_daily where pair = %s order by day",
                        (pair,)).fetchall()


@pytest.mark.db
def test_backfill_then_increments_and_reruns_add_nothing(conn, store, small_history):
    now = dt.datetime(2026, 10, 18, 0, 20, tzinfo=UTC)
    http = FakeBitstamp(small_history, now)
    first = run(conn, store, http)
    btc, eth = stored(conn, "btcusd"), stored(conn, "ethusd")
    assert btc[0]["day"] == dt.date(2026, 9, 1) and btc[-1]["day"] == dt.date(2026, 10, 17)   # never 10-18
    assert eth[0]["day"] == dt.date(2026, 9, 25) and len(eth) == 23
    assert len(btc) == 47 and first.rows_added == 47 + 23 and first.new_data
    assert btc[-1]["close"] == http.close("btcusd", dt.date(2026, 10, 17)) and btc[-1]["volume"] == 2.5
    # every response was archived and catalogued before it was parsed
    fetches = conn.execute("select count(*) n from ops.raw_fetches where source_id = 'bitstamp'").fetchone()["n"]
    assert fetches == len(http.calls) + http.list_calls == 11   # the list, then five ten-day windows per pair
    listed = conn.execute("select count(*) n from crypto.pair_listing where day = '2026-10-18'").fetchone()["n"]
    assert listed == 19                                      # what Bitstamp listed that day, every pair

    again = run(conn, store, FakeBitstamp(small_history, now))
    assert not again.new_data and again.rows_added == 0

    tomorrow = FakeBitstamp(small_history, now + dt.timedelta(days=1))
    later = run(conn, store, tomorrow)
    assert later.rows_added == 2                             # one new day per pair
    assert tomorrow.calls == [("btcusd", dt.date(2026, 10, 18)), ("ethusd", dt.date(2026, 10, 18))]


@pytest.mark.db
def test_a_pair_that_goes_quiet_fails_the_run_after_the_others_are_stored(conn, store, small_history):
    now = dt.datetime(2026, 10, 18, 0, 20, tzinfo=UTC)
    run(conn, store, FakeBitstamp(small_history, now))
    quiet = FakeBitstamp(small_history, now + dt.timedelta(days=2), silent={"ethusd"})
    with pytest.raises(RuntimeError, match=r"ethusd .*no candles from 2026-10-18"):
        run(conn, store, quiet)
    conn.rollback()
    assert stored(conn, "btcusd")[-1]["day"] == dt.date(2026, 10, 19)   # BTC was still stored and committed
    assert stored(conn, "ethusd")[-1]["day"] == dt.date(2026, 10, 17)


@pytest.mark.db
def test_a_pair_with_no_history_at_all_is_an_error(conn, store, small_history):
    http = FakeBitstamp(small_history, dt.datetime(2026, 10, 18, 0, 20, tzinfo=UTC), silent={"ethusd"})
    with pytest.raises(RuntimeError, match="no candles at all"):
        run(conn, store, http)


@pytest.mark.db
def test_a_refetched_day_that_differs_is_recorded_never_written_over(conn, store):
    from data_platform.core import db

    now = dt.datetime(2026, 10, 18, 7, 44, tzinfo=UTC)
    rows = parse.complete(parse.parse_ohlc(body("btcusd_2026-10-16_with_current.json"), "btcusd"), now)
    f1, sha1 = db.record_fetch(conn, store, source_id="bitstamp", method="GET", url="u", params={}, http_status=200,
                               body=b"{}", content_type="application/json", fetched_at=now)
    assert bs.store(conn, rows, f1, sha1, now) == (2, 0)
    assert bs.store(conn, rows, f1, sha1, now) == (0, 0)                  # identical: nothing, no conflict
    changed = [dict(rows[0], close=rows[0]["close"] + 1)]
    f2, sha2 = db.record_fetch(conn, store, source_id="bitstamp", method="GET", url="u", params={"x": 1},
                               http_status=200, body=b"{ }", content_type="application/json", fetched_at=now)
    assert bs.store(conn, changed, f2, sha2, now) == (0, 1)
    assert stored(conn, "btcusd")[0]["close"] == rows[0]["close"]
    conflict = conn.execute("select stored, incoming from ops.value_conflicts").fetchone()
    assert conflict["incoming"]["close"] == rows[0]["close"] + 1
    with pytest.raises(psycopg.Error):                                    # and the table refuses edits outright
        conn.execute("update crypto.ohlc_daily set close = 1")


@pytest.fixture
def whole_list(monkeypatch):
    """Every pair in the constructed list, history from 2026-10-01, thirty-day windows."""
    monkeypatch.setattr(bs, "HISTORY_START", dt.date(2026, 10, 1))
    monkeypatch.setattr(bs, "WINDOW_DAYS", 30)
    listed = {p: dt.date(2026, 10, 1) for p in parse.CORE_PAIRS}
    listed.update({"pepeusd": dt.date(2026, 10, 5), "1inchusd": dt.date(2026, 10, 1), "usdcusd": dt.date(2026, 10, 1),
                   "zzzusd": dt.date(2026, 10, 15)})
    return listed


@pytest.mark.db
def test_every_dollar_pair_is_collected_and_a_new_listing_needs_no_code_change(conn, store, whole_list):
    now = dt.datetime(2026, 10, 18, 0, 20, tzinfo=UTC)
    result = run(conn, store, FakeBitstamp(whole_list, now))
    pairs = {r["pair"] for r in conn.execute("select distinct pair from crypto.ohlc_daily")}
    assert pairs == set(parse.CORE_PAIRS) | {"pepeusd", "1inchusd", "usdcusd", "zzzusd"}
    assert "15 pairs" in result.message
    assert stored(conn, "zzzusd")[0]["day"] == dt.date(2026, 10, 15)       # a late listing: its whole history


@pytest.mark.db
def test_a_delisted_pair_is_a_note_but_a_delisted_core_pair_fails_the_run(conn, store, whole_list):
    now = dt.datetime(2026, 10, 18, 0, 20, tzinfo=UTC)
    run(conn, store, FakeBitstamp(whole_list, now))
    later = now + dt.timedelta(days=1)
    result = run(conn, store, FakeBitstamp(whole_list, later, delisted={"pepeusd"}, disabled={"zzzusd"}))
    assert "pepeusd: not collected, it is no longer listed (last candle 2026-10-17)" in result.message
    assert "zzzusd: not collected, trading is switched off (last candle 2026-10-17)" in result.message
    assert stored(conn, "btcusd")[-1]["day"] == dt.date(2026, 10, 18)     # the rest carried on
    with pytest.raises(RuntimeError, match="adausd is no longer in Bitstamp's list of pairs"):
        run(conn, store, FakeBitstamp(whole_list, later + dt.timedelta(days=1), delisted={"adausd"}))
    conn.rollback()
    assert stored(conn, "btcusd")[-1]["day"] == dt.date(2026, 10, 19)     # still stored before the run failed


@pytest.mark.db
def test_a_new_listing_with_no_complete_day_yet_is_a_note_not_a_failure(conn, store, whole_list):
    whole_list["zzzusd"] = dt.date(2026, 10, 18)                           # listed today: no finished day yet
    result = run(conn, store, FakeBitstamp(whole_list, dt.datetime(2026, 10, 18, 0, 20, tzinfo=UTC)))
    assert "zzzusd: listed, but no complete day yet" in result.message
