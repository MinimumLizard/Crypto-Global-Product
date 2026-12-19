"""crypto_events: each kind of event by hand; price events only while listed; regulator releases kept and tagged by
whole words; events never change when later days arrive; and the SEC feed parser."""
from __future__ import annotations

import datetime as dt

import pytest

from conftest import model_parameters
from data_platform.models.crypto_events import compute as ce

P = model_parameters("crypto_events")
D0 = dt.date(2026, 1, 1)
UTC = dt.timezone.utc


def day(k):
    return D0 + dt.timedelta(days=k)


class Inputs:
    def __init__(self, closes, listed_from=None, deep=None, listing=(), releases=()):
        self.closes, self.listed_from, self.deep = closes, listed_from or {}, deep or {}
        self.listing, self.releases, self.params = list(listing), list(releases), dict(P)

    def rows(self, dataset, columns="*", where="", params=(), order_by="", group_by=""):
        as_of = params[0] if params else None
        if dataset == "crypto.ohlc_daily":
            return [{"pair": p, "day": d, "close": c, "volume": 1.0} for p in sorted(self.closes)
                    for d, c in sorted(self.closes[p].items()) if as_of is None or d <= as_of]
        if dataset == "models.crypto_universe_daily":
            out = []
            for p in sorted(self.closes):
                for d in sorted(self.closes[p]):
                    if as_of is not None and d > as_of:
                        continue
                    since = self.listed_from.get(p)
                    on = since is not None and d >= since
                    out.append({"pair": p, "day": d, "eligible": on, "reason": None if on else "thin",
                                "deep_since": self.deep.get(p)})
            return out
        if dataset == "crypto.pair_listing":
            return [r for r in self.listing if as_of is None or r["day"] <= as_of]
        if dataset == "crypto.regulator_release":
            return [r for r in self.releases if as_of is None or r["published_at"].date() <= as_of]
        raise AssertionError(dataset)


def kinds(out, pair):
    return [(e["day"], e["kind"]) for e in out["models.crypto_events"] if e["pair"] == pair]


def flat(n, price=100.0):
    return {day(i): price * (1 + 0.001 * ((-1) ** i)) for i in range(n)}


def test_record_closes_large_moves_and_drawdowns_by_hand():
    closes = flat(200)
    closes[day(120)] = 130.0          # a jump of about 30%: a large rise and a new highest close
    for i in range(121, 200):
        closes[day(i)] = 130.0 * (1 + 0.001 * ((-1) ** i))
    closes[day(150)] = 60.0           # then a fall of more than half
    for i in range(151, 200):
        closes[day(i)] = 60.0 * (1 + 0.001 * ((-1) ** i))
    out = ce.compute(Inputs({"aaausd": closes}, {"aaausd": D0}), None)
    k = kinds(out, "aaausd")
    assert (day(0), "first_close") in k
    assert (day(120), "big_rise") in k and (day(120), "record_close") in k
    assert (day(150), "big_fall") in k and (day(150), "drawdown_50") in k
    assert not any(kind == "drawdown_75" for _, kind in k)
    assert sum(kind == "record_close" for _, kind in k) == 1            # small wiggles to new highs right after: no


def test_price_events_count_only_while_the_coin_is_listed():
    closes = flat(200)
    closes[day(120)] = 130.0
    out = ce.compute(Inputs({"aaausd": closes}, {"aaausd": day(150)}), None)
    k = kinds(out, "aaausd")
    assert not any(kind in ("big_rise", "record_close") for _, kind in k)
    assert (day(150), "listed") in k


def test_listing_and_coverage_events():
    closes = {"aaausd": flat(60)}
    listing = [{"pair": "aaausd", "day": day(10), "trading": True}, {"pair": "bbbusd", "day": day(11), "trading": True},
               {"pair": "aaausd", "day": day(11), "trading": False}, {"pair": "btceur", "day": day(11), "trading": True}]
    out = ce.compute(Inputs(closes, {"aaausd": day(30)}, {"aaausd": day(40)}, listing), None)
    e = {(x["pair"], x["day"], x["kind"]): x for x in out["models.crypto_events"]}
    assert ("aaausd", day(11), "exchange_removed") in e and e[("aaausd", day(11), "exchange_removed")]["detail"] == "trading_off"
    assert ("bbbusd", day(11), "exchange_added") in e
    assert not any(p == "btceur" for p, _, _ in e)                     # coins in dollars only
    assert ("aaausd", day(30), "listed") in e and ("aaausd", day(40), "deep_coverage") in e


def test_regulator_releases_are_kept_and_tagged_by_whole_words():
    def rel(guid, title, summary=""):
        return {"agency": "sec", "guid": guid, "published_at": dt.datetime(2026, 3, 1, 15, tzinfo=UTC), "title": title,
                "link": f"https://www.sec.gov/newsroom/press-releases/{guid}", "summary": summary}
    releases = [rel("1", "SEC Charges Promoters of Crypto-Asset Scheme Involving Bitcoin and Ether"),
                rel("2", "SEC Announces Agenda for Small Business Forum"),
                rel("3", "Statement on Tokenization", "digital assets and Solana-based tokens"),
                rel("4", "Whether markets were orderly")]                 # "Ether" inside a word: not a match
    out = ce.compute(Inputs({}, releases=releases), dt.date(2026, 3, 1))
    news = {n["guid"]: n for n in out["models.crypto_regulator_news"]}
    assert set(news) == {"1", "3"}
    assert news["1"]["pairs"] == ["btcusd", "ethusd"] and news["1"]["day"] == dt.date(2026, 3, 1)
    assert news["3"]["pairs"] == ["solusd"]


def test_bitcoins_halvings_are_events():
    out = ce.compute(Inputs({"btcusd": {dt.date(2024, 4, 19) + dt.timedelta(days=i): 60000.0 for i in range(5)}}), None)
    assert (dt.date(2024, 4, 20), "halving") in kinds(out, "btcusd")


def test_events_never_change_when_later_days_arrive():
    closes = flat(260)
    closes[day(120)] = 130.0
    for i in range(121, 260):
        closes[day(i)] = 125.0 + (i % 7)
    inputs = Inputs({"aaausd": closes}, {"aaausd": day(31)}, {"aaausd": day(59)})
    for cut in (day(100), day(150), day(259)):
        early = {(e["pair"], e["day"], e["kind"]): e for e in ce.compute(inputs, cut)["models.crypto_events"]}
        late = {(e["pair"], e["day"], e["kind"]): e for e in ce.compute(inputs, None)["models.crypto_events"]
                if e["day"] <= cut}
        assert early == late and early


def test_the_sec_feed_parser():
    from data_platform.collectors.us_regulators import parse

    body = b"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Press Releases</title>
    <item><title>SEC Charges Crypto Promoter</title><link>https://www.sec.gov/newsroom/press-releases/2026-120</link>
    <description>&lt;p&gt;The Securities and Exchange Commission today &lt;b&gt;charged&lt;/b&gt;</description>
    <pubDate>Mon, 14 Dec 2026 10:30:00 -0500</pubDate><guid>https://www.sec.gov/newsroom/press-releases/2026-120</guid></item>
    </channel></rss>"""
    (row,) = parse.parse_rss(body, "sec")
    assert row["published_at"] == dt.datetime(2026, 12, 14, 15, 30, tzinfo=UTC)
    assert row["summary"] == "The Securities and Exchange Commission today charged"
    with pytest.raises(parse.FeedFormatError, match="DOCTYPE"):
        parse.parse_rss(b'<!DOCTYPE x [<!ENTITY a "b">]><rss/>', "sec")
    with pytest.raises(parse.FeedFormatError, match="https link"):
        parse.parse_rss(body.replace(b"https://www.sec.gov/newsroom/press-releases/2026-120</link>", b"javascript:x</link>"), "sec")


@pytest.mark.db
def test_the_collector_and_the_model_run_on_the_database(conn, store):
    from conftest import run_models
    from data_platform.collectors.bitstamp.collector import store as store_candles
    from data_platform.collectors.us_regulators import collector as rc
    from data_platform.core import db
    from data_platform.core.collector import Context
    from data_platform.core.http import Response

    now = dt.datetime(2026, 3, 2, 1, tzinfo=UTC)
    feed = (b'<?xml version="1.0"?><rss version="2.0"><channel><item><title>SEC Statement on Bitcoin Custody</title>'
            b'<link>https://www.sec.gov/newsroom/press-releases/2026-1</link><pubDate>Sun, 01 Mar 2026 15:00:00 +0000</pubDate>'
            b'</item></channel></rss>')

    class FakeSEC:
        def request(self, method, url, params=None):
            return Response(method, url, params, 200, feed, "application/rss+xml", now)

    assert rc.USRegulatorsCollector(Context(conn, store, FakeSEC(), None, now)).collect().rows_added == 1
    assert rc.USRegulatorsCollector(Context(conn, store, FakeSEC(), None, now)).collect().rows_added == 0
    fetch_id, sha = db.record_fetch(conn, store, source_id="bitstamp", method="GET", url="https://x/", params={},
                                    http_status=200, body=b"{}", content_type="application/json", fetched_at=now)
    store_candles(conn, [{"pair": "btcusd", "day": day(i), "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0,
                          "volume": 1e6} for i in range(60)], fetch_id, sha, now)
    conn.commit()
    run_models(conn, ["crypto_universe", "crypto_events"])
    news = conn.execute("select pairs from models.crypto_regulator_news").fetchone()
    assert news["pairs"] == ["btcusd"]
    assert conn.execute("select count(*) n from models.crypto_events where kind = 'first_close'").fetchone()["n"] == 1
