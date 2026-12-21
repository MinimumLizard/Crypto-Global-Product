"""US regulators' press releases from their RSS feeds: pure functions, bytes in, rows out. No network, no database.

The SEC's feeds (https://www.sec.gov/about/secrss.shtml): press releases at https://www.sec.gov/rss/news/press.xml,
an RSS 2.0 document: <rss><channel><item><title/><link/><description/><pubDate/><guid/></item>...</channel></rss>.
A feed with a DOCTYPE is refused outright (none is needed, and it is how entity tricks get in).
"""
from __future__ import annotations

import datetime as dt
import email.utils
import re
import xml.etree.ElementTree as ET

TAG = re.compile(r"<[^>]+>")


class FeedFormatError(ValueError):
    pass


def _text(item, name: str) -> str | None:
    el = item.find(name)
    if el is None or el.text is None:
        return None
    return re.sub(r"\s+", " ", TAG.sub(" ", el.text)).strip() or None


def parse_rss(body: bytes, agency: str) -> list[dict]:
    """Every item: [{agency, guid, published_at, title, link, summary}], in the feed's order."""
    if b"<!DOCTYPE" in body[:2000].upper() or b"<!ENTITY" in body.upper():
        raise FeedFormatError(f"{agency}: the feed declares a DOCTYPE or entities; refused")
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        raise FeedFormatError(f"{agency}: the feed is not XML ({exc})") from None
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise FeedFormatError(f"{agency}: not an RSS document (root {root.tag!r})")
    rows, seen = [], set()
    for item in channel.findall("item"):
        title, link = _text(item, "title"), _text(item, "link")
        if not title or not link or not link.startswith("https://"):
            raise FeedFormatError(f"{agency}: an item without a title or an https link: {title!r} {link!r}")
        guid = _text(item, "guid") or link
        if guid in seen:
            continue
        seen.add(guid)
        when = _text(item, "pubDate")
        try:
            published = email.utils.parsedate_to_datetime(when) if when else None
        except (TypeError, ValueError):
            published = None
        if published is None:
            raise FeedFormatError(f"{agency}: {guid}: no readable pubDate ({when!r})")
        if published.tzinfo is None:
            published = published.replace(tzinfo=dt.timezone.utc)
        summary = _text(item, "description")
        rows.append({"agency": agency, "guid": guid[:500], "published_at": published.astimezone(dt.timezone.utc),
                     "title": title[:500], "link": link[:1000], "summary": summary[:2000] if summary else None})
    return rows
