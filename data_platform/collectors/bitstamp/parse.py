"""Bitstamp's daily candles: pure functions, bytes in, rows out. No network, no database.

The endpoint (https://www.bitstamp.net/api/ , "OHLC data"):
    GET /api/v2/ohlc/{pair}/?step=86400&limit=1000&start=<unix seconds>
answers {"data": {"pair": "BTC/USD", "ohlc": [{"timestamp": "1315958400", "open": "5.58", ...}, ...]}}.

What was measured on 2026-10-18 (and is relied on here):
  * each daily candle's timestamp is the start of its UTC day (a multiple of 86400);
  * the answer holds the candles whose timestamp lies in [start, start + limit x step): a window of days, not a count
    (ETH/USD from 2017-08-10 with limit 10 returned 4 candles, from its listing on 2017-08-16);
  * the window includes the current, unfinished day, whose figures keep changing until 24:00 UTC. It is never stored;
  * BTC/USD has a candle for every day from 2011-09-14, with no gaps.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re

from ...core import assets

DAY_SECONDS = 86400
# A day's candle is treated as final only this long after its UTC day ends, so a trade booked a moment late can
# never leave a stored day different from Bitstamp's final figure.
SETTLE = dt.timedelta(minutes=10)

# The pairs that must always be collected: the ten majors with the longest Bitstamp history, and ETH priced in
# bitcoin. Every other pair is discovered each day from Bitstamp's own list (parse_pairs_info, select_pairs), so a coin
# Bitstamp adds is collected without a code change. If one of these is ever missing from the list, or stops trading,
# the run fails loudly: the site's charts and cross-checks are built on them.
CORE_PAIRS: dict[str, str] = {
    "btcusd": "BTC/USD",
    "ethusd": "ETH/USD",
    "xrpusd": "XRP/USD",
    "ltcusd": "LTC/USD",
    "solusd": "SOL/USD",
    "adausd": "ADA/USD",
    "linkusd": "LINK/USD",
    "dogeusd": "DOGE/USD",
    "avaxusd": "AVAX/USD",
    "dotusd": "DOT/USD",
    "ethbtc": "ETH/BTC",
}
# Besides the core pairs, which quote currencies are collected: every pair priced in US dollars. (Pairs in euros,
# pounds or stablecoins repeat the same coins in another currency, and would only multiply the requests.)
COLLECTED_QUOTES = ("usd",)
NAME = re.compile(r"^([A-Z0-9]{1,15})/([A-Z0-9]{2,6})$")
SYMBOL = re.compile(r"^[a-z0-9]{3,21}$")


def default_name(pair: str) -> str:
    """The name Bitstamp's OHLC answer echoes for a pair, e.g. "BTC/USD" for btcusd."""
    if pair in CORE_PAIRS:
        return CORE_PAIRS[pair]
    base, quote = assets.split_pair(pair)
    return f"{base.upper()}/{quote.upper()}"


def parse_pairs_info(body: bytes) -> list[dict]:
    """Bitstamp's list of trading pairs, validated: [{pair, name, base, quote, trading, description}].

    The endpoint (https://www.bitstamp.net/api/ , "Trading pairs info"): GET /api/v2/trading-pairs-info/ answers a
    list of {"name": "BTC/USD", "url_symbol": "btcusd", "trading": "Enabled", "description": "Bitcoin / U.S. dollar",
    ...}. Every pair must be named BASE/QUOTE with url_symbol equal to the two joined in lower case; anything else
    fails the run rather than being guessed at.
    """
    try:
        doc = json.loads(body)
    except ValueError as exc:
        raise BitstampFormatError(f"trading-pairs-info: the response is not JSON ({exc})") from None
    if not isinstance(doc, list) or not doc:
        raise BitstampFormatError(f"trading-pairs-info: expected a non-empty list, got {str(doc)[:200]}")
    out, seen = [], set()
    for item in doc:
        if not isinstance(item, dict):
            raise BitstampFormatError(f"trading-pairs-info: an entry is not an object: {str(item)[:100]}")
        name, symbol = item.get("name"), item.get("url_symbol")
        m = NAME.match(name or "")
        if not m or not isinstance(symbol, str) or not SYMBOL.match(symbol):
            raise BitstampFormatError(f"trading-pairs-info: unexpected pair {name!r} / {symbol!r}")
        base, quote = m.group(1).lower(), m.group(2).lower()
        if symbol != base + quote:
            raise BitstampFormatError(f"trading-pairs-info: {symbol!r} is not {name!r} in lower case")
        if symbol in seen:
            raise BitstampFormatError(f"trading-pairs-info: {symbol} is listed twice")
        seen.add(symbol)
        trading = item.get("trading")
        if trading not in ("Enabled", "Disabled"):
            raise BitstampFormatError(f"trading-pairs-info: {symbol} has trading {trading!r}")
        description = item.get("description")
        out.append({"pair": symbol, "name": name, "base": base, "quote": quote, "trading": trading == "Enabled",
                    "description": description.strip() if isinstance(description, str) else None})
    return out


def select_pairs(listing: list[dict], register: "assets.Register") -> tuple[list[dict], list[str]]:
    """Which listed pairs to collect, core pairs first: every core pair, and every pair quoted in a collected
    currency whose base is not a government currency. Returns (pairs to collect, problems with the core pairs)."""
    by_pair = {p["pair"]: p for p in listing}
    problems = []
    for pair, name in CORE_PAIRS.items():
        p = by_pair.get(pair)
        if p is None:
            problems.append(f"{pair} is no longer in Bitstamp's list of pairs")
        elif not p["trading"]:
            problems.append(f"{pair} is listed with trading disabled")
        elif p["name"] != name:
            problems.append(f"{pair} is now named {p['name']!r}, not {name!r}")
    chosen = [by_pair[p] for p in CORE_PAIRS if p in by_pair and by_pair[p]["trading"]]
    for p in sorted(listing, key=lambda p: p["pair"]):
        if p["pair"] in CORE_PAIRS or not p["trading"] or p["quote"] not in COLLECTED_QUOTES:
            continue
        if register.get(p["base"]).kind == "fiat":
            continue
        chosen.append(p)
    return chosen, problems


class BitstampFormatError(ValueError):
    """The response is not what the collector was built for. Never guessed around: the run fails and says why."""


def _number(value, field: str, day: dt.date) -> float:
    try:
        x = float(value)
    except (TypeError, ValueError):
        raise BitstampFormatError(f"{day}: {field} is {value!r}, not a number") from None
    if not math.isfinite(x):
        raise BitstampFormatError(f"{day}: {field} is {value!r}")
    return x


def day_of(timestamp) -> dt.date:
    ts = int(timestamp)
    if ts % DAY_SECONDS:
        raise BitstampFormatError(f"timestamp {timestamp} is not the start of a UTC day")
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).date()


def unix(day: dt.date) -> int:
    return int(dt.datetime.combine(day, dt.time(), dt.timezone.utc).timestamp())


def parse_ohlc(body: bytes, pair: str, name: str | None = None) -> list[dict]:
    """Every candle in one response, validated, oldest first: [{pair, day, open, high, low, close, volume}].
    `name` is the pair's name in Bitstamp's list ("BTC/USD"); the answer must echo it."""
    try:
        doc = json.loads(body)
    except ValueError as exc:
        raise BitstampFormatError(f"{pair}: the response is not JSON ({exc})") from None
    data = doc.get("data") if isinstance(doc, dict) else None
    if not isinstance(data, dict) or "ohlc" not in data:
        raise BitstampFormatError(f"{pair}: no data.ohlc in the response: {str(doc)[:200]}")
    try:
        expected = name or default_name(pair)
    except ValueError:
        raise BitstampFormatError(f"{pair} is not a pair the collector understands") from None
    if data.get("pair") != expected:
        raise BitstampFormatError(f"{pair}: the response is for {data.get('pair')!r}, not {expected!r}")
    rows: list[dict] = []
    for candle in data["ohlc"]:
        day = day_of(candle["timestamp"])
        row = {"pair": pair, "day": day}
        for field in ("open", "high", "low", "close", "volume"):
            row[field] = _number(candle.get(field), field, day)
        if not (0 < row["low"] <= min(row["open"], row["close"]) and row["high"] >= max(row["open"], row["close"])):
            raise BitstampFormatError(f"{pair} {day}: inconsistent candle {row}")
        if row["volume"] < 0:
            raise BitstampFormatError(f"{pair} {day}: negative volume {row['volume']}")
        if rows and day <= rows[-1]["day"]:
            raise BitstampFormatError(f"{pair}: candles out of order at {day}")
        rows.append(row)
    return rows


def last_complete_day(now: dt.datetime) -> dt.date:
    """The latest UTC day whose candle is final at `now` (its day ended at least SETTLE ago)."""
    return (now.astimezone(dt.timezone.utc) - SETTLE).date() - dt.timedelta(days=1)


def complete(rows: list[dict], fetched_at: dt.datetime) -> list[dict]:
    """Only candles whose UTC day had ended (plus SETTLE) when the response was fetched."""
    until = last_complete_day(fetched_at)
    return [r for r in rows if r["day"] <= until]

