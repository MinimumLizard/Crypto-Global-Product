"""CoinMarketCap's latest listings: pure functions, bytes in, rows out. No network, no database.

The endpoint (https://coinmarketcap.com/api/documentation/v1/ , "Listings Latest"):
    GET /v1/cryptocurrency/listings/latest?start=1&limit=1000&convert=USD&sort=market_cap
    header X-CMC_PRO_API_KEY: <key>          (never in the query string: query strings are archived)
answers {"status": {"timestamp": "...Z", "error_code": 0, "error_message": null, "credit_count": 5},
         "data": [{"id": 1, "name": "Bitcoin", "symbol": "BTC", "slug": "bitcoin", "cmc_rank": 1,
                   "circulating_supply": ..., "total_supply": ..., "max_supply": ... or null, "tags": [...],
                   "date_added": "...Z", "quote": {"USD": {"price": ..., "volume_24h": ..., "market_cap": ...,
                   "fully_diluted_market_cap": ..., "percent_change_24h": ..., "percent_change_7d": ...,
                   "percent_change_30d": ..., "last_updated": "...Z"}}}, ...]}

The Basic plan costs one credit per 200 coins, and allows 10,000 credits a month: 1,000 coins once a day is 5 credits a
day, about 150 a month. What is rejected (and fails the run, never guessed around): an error status, a missing or
duplicate id, a non-positive price, a negative supply or volume, a rank that is not a positive whole number.
"""
from __future__ import annotations

import datetime as dt
import json
import math

LIMIT = 1000


class CoinMarketCapFormatError(ValueError):
    pass


def _ts(value, field: str) -> dt.datetime:
    if not isinstance(value, str):
        raise CoinMarketCapFormatError(f"{field} is {value!r}, not a time")
    try:
        t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise CoinMarketCapFormatError(f"{field} is {value!r}, not a time") from None
    if t.tzinfo is None:
        raise CoinMarketCapFormatError(f"{field} {value!r} has no time zone")
    return t.astimezone(dt.timezone.utc)


def _num(value, field: str, *, optional: bool = True, positive: bool = False) -> float | None:
    if value is None and optional:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CoinMarketCapFormatError(f"{field} is {value!r}, not a number")
    x = float(value)
    if not math.isfinite(x) or x < 0 or (positive and x == 0):
        raise CoinMarketCapFormatError(f"{field} is {value!r}")
    return x


def _pct(value, field: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise CoinMarketCapFormatError(f"{field} is {value!r}, not a number")
    return float(value) / 100.0          # CoinMarketCap gives per cent; we store fractions everywhere


def parse_listings(body: bytes) -> tuple[dt.datetime, list[dict]]:
    """(the snapshot's time, one row per coin). Rows: cmc_id, symbol, name, slug, cmc_rank, price, volume_24h,
    market_cap, fully_diluted_market_cap, circulating_supply, total_supply, max_supply, ret_24h, ret_7d, ret_30d,
    tags, date_added, quote_updated_at. Fractions, not per cent."""
    try:
        doc = json.loads(body)
    except ValueError as exc:
        raise CoinMarketCapFormatError(f"the response is not JSON ({exc})") from None
    status = doc.get("status") if isinstance(doc, dict) else None
    if not isinstance(status, dict):
        raise CoinMarketCapFormatError(f"no status in the response: {str(doc)[:200]}")
    if status.get("error_code") not in (0, "0", None):
        raise CoinMarketCapFormatError(f"CoinMarketCap error {status.get('error_code')}: {status.get('error_message')}")
    at = _ts(status.get("timestamp"), "status.timestamp")
    data = doc.get("data")
    if not isinstance(data, list) or not data:
        raise CoinMarketCapFormatError("no coins in the response")
    rows, seen = [], set()
    for c in data:
        if not isinstance(c, dict):
            raise CoinMarketCapFormatError(f"an entry is not an object: {str(c)[:100]}")
        cid = c.get("id")
        if not isinstance(cid, int) or isinstance(cid, bool) or cid <= 0 or cid in seen:
            raise CoinMarketCapFormatError(f"bad or repeated id {cid!r}")
        seen.add(cid)
        where = f"coin {cid}"
        rank = c.get("cmc_rank")
        if not isinstance(rank, int) or isinstance(rank, bool) or rank <= 0:
            raise CoinMarketCapFormatError(f"{where}: cmc_rank is {rank!r}")
        usd = (c.get("quote") or {}).get("USD")
        if not isinstance(usd, dict):
            raise CoinMarketCapFormatError(f"{where}: no USD quote")
        symbol, name, slug = c.get("symbol"), c.get("name"), c.get("slug")
        if not all(isinstance(v, str) and v.strip() for v in (symbol, name, slug)):
            raise CoinMarketCapFormatError(f"{where}: missing symbol, name or slug")
        tags = c.get("tags") or []
        if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
            raise CoinMarketCapFormatError(f"{where}: tags are {tags!r}")
        rows.append({
            "cmc_id": cid, "symbol": symbol.strip(), "name": name.strip(), "slug": slug.strip(), "cmc_rank": rank,
            "price": _num(usd.get("price"), f"{where} price", optional=False, positive=True),
            "volume_24h": _num(usd.get("volume_24h"), f"{where} volume_24h"),
            "market_cap": _num(usd.get("market_cap"), f"{where} market_cap"),
            "fully_diluted_market_cap": _num(usd.get("fully_diluted_market_cap"), f"{where} fully_diluted_market_cap"),
            "circulating_supply": _num(c.get("circulating_supply"), f"{where} circulating_supply"),
            "total_supply": _num(c.get("total_supply"), f"{where} total_supply"),
            "max_supply": _num(c.get("max_supply"), f"{where} max_supply"),
            "ret_24h": _pct(usd.get("percent_change_24h"), f"{where} percent_change_24h"),
            "ret_7d": _pct(usd.get("percent_change_7d"), f"{where} percent_change_7d"),
            "ret_30d": _pct(usd.get("percent_change_30d"), f"{where} percent_change_30d"),
            "tags": sorted(set(tags)),
            "date_added": _ts(c["date_added"], f"{where} date_added").date() if c.get("date_added") else None,
            "quote_updated_at": _ts(usd.get("last_updated"), f"{where} last_updated") if usd.get("last_updated") else None,
        })
    return at, rows
