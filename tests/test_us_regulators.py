"""The US regulators' press-release collector: the feed parser on constructed feeds, then the collector against a
fake feed (archived, append-only, reruns add nothing)."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

from data_platform.collectors.us_regulators import collector as usr
from data_platform.collectors.us_regulators import parse
from data_platform.core.collector import Context
from data_platform.core.http import Response

UTC = dt.timezone.utc
FEED = (Path(__file__).parent / "fixtures" / "us_regulators" / "sec_press_constructed.xml").read_bytes()


def test_every_item_is_read_once_with_its_time_in_utc_and_markup_removed():
    rows = parse.parse_rss(FEED, "sec")
    assert [r["guid"] for r in rows] == ["2026-901", "2026-900"]          # the repeated item is kept once
    first = rows[0]
    assert first["published_at"] == dt.datetime(2026, 12, 17, 19, 30, tzinfo=UTC)
    assert first["link"] == "https://www.sec.gov/newsroom/press-releases/2026-901"
    assert first["summary"].startswith("The staff discussed how broker-dealers may hold crypto assets")
    assert "<" not in first["summary"]


@pytest.mark.parametrize("doc, message", [
    (b'<?xml version="1.0"?><!DOCTYPE rss [<!ENTITY x "y">]><rss><channel/></rss>', "DOCTYPE"),
    (b"not xml at all", "not XML"),
    (b"<feed><entry/></feed>", "not an RSS document"),
    (b"<rss><channel><item><title>T</title><link>http://example.com/a</link>"
     b"<pubDate>Thu, 17 Dec 2026 14:30:00 -0500</pubDate></item></channel></rss>", "https link"),
    (b"<rss><channel><item><title>T</title><link>https://www.sec.gov/a</link></item></channel></rss>", "pubDate"),
])
def test_anything_unexpected_is_refused_with_a_reason(doc, message):
    with pytest.raises(parse.FeedFormatError, match=message):
        parse.parse_rss(doc, "sec")


class FakeFeeds:
    def __init__(self, body: bytes, now: dt.datetime):
        self.body, self.now, self.calls = body, now, []

    def request(self, method, url, params=None, headers=None):
        self.calls.append(url)
        return Response(method, url, params, 200, self.body, "application/rss+xml", self.now)


def run(conn, store, http):
    result = usr.USRegulatorsCollector(Context(conn, store, http, None, http.now)).collect()
    conn.commit()
    return result


@pytest.mark.db
def test_releases_are_archived_stored_once_and_never_written_over(conn, store):
    now = dt.datetime(2026, 12, 18, 6, 0, tzinfo=UTC)
    http = FakeFeeds(FEED, now)
    first = run(conn, store, http)
    assert first.rows_added == 2 and first.new_data and http.calls == list(usr.FEEDS.values())
    fetches = conn.execute("select count(*) n from ops.raw_fetches where source_id = 'us_regulators'").fetchone()["n"]
    assert fetches == 1
    again = run(conn, store, FakeFeeds(FEED, now + dt.timedelta(hours=8)))
    assert again.rows_added == 0 and not again.new_data
    # a summary reworded later is not a new release (only the title and link identify what was said)
    reworded = FEED.replace(b"The forum will be held in March.", b"The forum will be held in April.")
    assert run(conn, store, FakeFeeds(reworded, now + dt.timedelta(hours=16))).rows_added == 0
    rows = conn.execute("select agency, guid, title from crypto.regulator_release order by guid").fetchall()
    assert [(r["agency"], r["guid"]) for r in rows] == [("sec", "2026-900"), ("sec", "2026-901")]
