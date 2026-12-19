"""CoinMarketCap's latest listings, once a day:  python -m data_platform.jobs.collect coinmarketcap_basic

The whole market, not only the coins our price source trades: the 1,000 largest crypto-assets by market
capitalisation, each with its price, market capitalisation, fully diluted value, 24-hour volume, supplies and
CoinMarketCap's own tags. Stored as one snapshot per UTC day in crypto.market_snapshot (decision 0028).

  * Switched off until the owners create the free API key (secret COINMARKETCAP_API_KEY) and confirm in writing that
    the Basic plan covers this product and keeping a daily history (config/sources.yaml: coinmarketcap_basic).
  * The key goes in a request header, never in the query string, so it is never archived with the response.
  * One snapshot a day: a run on a day that already has one fetches nothing (so a second run never spends credits or
    records the market's intraday moves as conflicts).
  * Every response is archived before it is parsed; anything unexpected fails the run with the reason.
"""
from __future__ import annotations

import datetime as dt
import os

from ...core import db
from ...core.collector import Collector, Result
from . import parse

API = "https://pro-api.coinmarketcap.com/v1/cryptocurrency/listings/latest"
KEY_ENV = "COINMARKETCAP_API_KEY"


def store(conn, at: dt.datetime, rows: list[dict], fetch_id: int, sha256: str,
          fetched_at: dt.datetime) -> tuple[int, int]:
    day = at.date()
    out = [dict(r, day=day, snapshot_at=at, raw_sha256=sha256, fetch_id=fetch_id, fetched_at=fetched_at) for r in rows]
    return db.insert_facts(conn, "crypto.market_snapshot", out, key=["cmc_id", "day"], fetch_id=fetch_id,
                           compare_ignore=("fetch_id", "fetched_at", "ingested_at", "raw_sha256"))


class CoinMarketCapCollector(Collector):
    source_id = "coinmarketcap_basic"
    job = "collect"

    def collect(self) -> Result:
        today = self.ctx.today_utc
        have = self.ctx.conn.execute("select count(*) n from crypto.market_snapshot where day = %s", (today,)).fetchone()["n"]
        if have:
            return Result(new_data=False, message=f"today's snapshot ({today}, {have} coins) is already stored")
        key = os.environ.get(KEY_ENV)
        if not key:
            raise RuntimeError(f"{KEY_ENV} is not set: create the free key at coinmarketcap.com/api and add it as a secret")
        f = self.fetch("GET", API, {"start": 1, "limit": parse.LIMIT, "convert": "USD", "sort": "market_cap"},
                       note="listings/latest", headers={"X-CMC_PRO_API_KEY": key, "Accept": "application/json"})
        at, rows = parse.parse_listings(f.body)
        added, conflicts = store(self.ctx.conn, at, rows, f.fetch_id, f.sha256, f.response.fetched_at)
        message = f"{added} coins in the {at.date()} snapshot"
        if conflicts:
            message += f"; {conflicts} differ from a stored row (ops.value_conflicts)"
        return Result(rows_added=added, new_data=bool(added), message=message, conflicts=conflicts)
