"""US macro figures from the agencies themselves (decision 0029). Four collectors, one per source:

  python -m data_platform.jobs.collect federal_reserve_board   # H.4.1: the Fed's total assets and reverse repos (weekly)
  python -m data_platform.jobs.collect us_treasury_fiscal_data # the Treasury General Account, daily (Fiscal Data API)
  python -m data_platform.jobs.collect us_treasury_yields      # the daily par yield curve
  python -m data_platform.jobs.collect bls                     # CPI, core CPI and unemployment (monthly)

Every response is archived before it is parsed, and a figure already stored is never written over: a revised figure
is recorded in ops.value_conflicts for a person to look at (core.db.insert_facts). Not FRED's service, whose terms
need written consent for commercial use (config/sources.yaml).
"""
from __future__ import annotations

import datetime as dt

from ...core import db
from ...core.collector import Collector, Result
from . import parse

H41_ZIP = "https://www.federalreserve.gov/releases/h41/data/FRB_h41_xml.zip"
DTS_API = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/operating_cash_balance"
YIELDS_XML = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"
BLS_API = "https://api.bls.gov/publicAPI/v1/timeseries/data/{series}"

HISTORY_START = dt.date(2011, 1, 1)    # from the year bitcoin's prices begin on Bitstamp


def store(conn, source_id: str, rows: list[dict], f) -> int:
    rows = [dict(r, source_id=source_id, raw_sha256=f.sha256, fetch_id=f.fetch_id, fetched_at=f.response.fetched_at)
            for r in rows]
    added, _ = db.insert_facts(conn, "macro.observation", rows, key=["series", "day"], fetch_id=f.fetch_id,
                               compare_ignore=("fetch_id", "fetched_at", "ingested_at", "raw_sha256", "source_series"))
    return added


def last_day(conn, series: list[str]) -> dt.date | None:
    row = conn.execute("select max(day) d from macro.observation where series = any(%s)", (series,)).fetchone()
    return row["d"] if row else None


def _result(added: int, what: str) -> Result:
    return Result(rows_added=added, new_data=bool(added), message=f"{added} new {what} figure(s)")


class FedH41Collector(Collector):
    """The whole H.4.1 history is one zip; the release is weekly (Thursdays), so the schedule runs it once a week."""
    source_id = "federal_reserve_board"
    job = "collect"

    def collect(self) -> Result:
        f = self.fetch("GET", H41_ZIP, None, note="H.4.1 release data (XML)")
        rows = [r for r in parse.parse_h41(f.body) if r["day"] >= HISTORY_START]
        return _result(store(self.ctx.conn, self.source_id, rows, f), "H.4.1")


class TreasuryCashCollector(Collector):
    source_id = "us_treasury_fiscal_data"
    job = "collect"
    PAGE = 5000

    def collect(self) -> Result:
        last = last_day(self.ctx.conn, ["tga"])
        since = (last - dt.timedelta(days=7)) if last else HISTORY_START
        added, page, pages = 0, 1, 1
        while page <= pages:
            params = {"fields": "record_date,account_type,open_today_bal,close_today_bal",
                      "filter": f"record_date:gte:{since.isoformat()}", "sort": "record_date",
                      "page[size]": str(self.PAGE), "page[number]": str(page), "format": "json"}
            f = self.fetch("GET", DTS_API, params, note=f"DTS operating cash balance, page {page}")
            rows, pages = parse.parse_dts_cash(f.body)
            added += store(self.ctx.conn, self.source_id, rows, f)
            page += 1
            if page > 50:
                raise RuntimeError("DTS: more than 50 pages; refusing to go on")
        return _result(added, "Treasury cash")


class TreasuryYieldsCollector(Collector):
    source_id = "us_treasury_yields"
    job = "collect"

    def collect(self) -> Result:
        last = last_day(self.ctx.conn, ["ust_10y"])
        today = self.ctx.today_utc
        first_year = (last - dt.timedelta(days=7)).year if last else HISTORY_START.year
        added = 0
        for year in range(first_year, today.year + 1):
            params = {"data": "daily_treasury_yield_curve", "field_tdr_date_value": str(year)}
            f = self.fetch("GET", YIELDS_XML, params, note=f"par yield curve {year}")
            added += store(self.ctx.conn, self.source_id, parse.parse_yield_curve(f.body), f)
        return _result(added, "yield")


class BLSCollector(Collector):
    """Version 1 of the BLS public API needs no key and returns the last three years of each series; the daily runs
    build the history up from there (25 requests a day are allowed without a key; this makes three)."""
    source_id = "bls"
    job = "collect"

    def collect(self) -> Result:
        added = 0
        for series in parse.BLS_SERIES:
            f = self.fetch("GET", BLS_API.format(series=series), None, note=f"BLS {series}")
            added += store(self.ctx.conn, self.source_id, parse.parse_bls(f.body), f)
        return _result(added, "BLS")


COLLECTORS = (FedH41Collector, TreasuryCashCollector, TreasuryYieldsCollector, BLSCollector)
