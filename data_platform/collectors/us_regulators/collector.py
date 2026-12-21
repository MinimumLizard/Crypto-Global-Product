"""US regulators' press releases, a few times a day:  python -m data_platform.jobs.collect us_regulators

The SEC's press-release feed. The SEC says the information on sec.gov "may be copied or further distributed by users
of the web site without the SEC's permission" and asks for a citation, which the site gives. It limits automated
access to 10 requests a second; this makes one request a run. (The CFTC's feeds have been paused since October
2026; its releases are public domain too, and a feed can be added here when they return.)

Every response is archived before it is parsed; a release already stored is not written again (append-only).
"""
from __future__ import annotations

from ...core import db
from ...core.collector import Collector, Result
from . import parse

FEEDS = {"sec": "https://www.sec.gov/rss/news/press.xml"}


class USRegulatorsCollector(Collector):
    source_id = "us_regulators"
    job = "collect"

    def collect(self) -> Result:
        added = 0
        for agency, url in FEEDS.items():
            f = self.fetch("GET", url, None, note=f"{agency} press releases")
            rows = [dict(r, raw_sha256=f.sha256, fetch_id=f.fetch_id, fetched_at=f.response.fetched_at)
                    for r in parse.parse_rss(f.body, agency)]
            n, _ = db.insert_facts(self.ctx.conn, "crypto.regulator_release", rows, key=["agency", "guid"],
                                   fetch_id=f.fetch_id,
                                   compare_ignore=("fetch_id", "fetched_at", "ingested_at", "raw_sha256", "summary"))
            added += n
        return Result(rows_added=added, new_data=bool(added), message=f"{added} new release(s)")
