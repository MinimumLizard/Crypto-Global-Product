"""crypto_events: what happened to each coin, as known on the day it happened, and US regulators' releases about
crypto-assets with the coins they name. Every event for day D uses data up to D only. See METHOD.md."""
from __future__ import annotations

import re
from collections import defaultdict

import numpy as np
import pandas as pd

from .._lib.crypto import HALVINGS, candles


def coin_events(pair: str, frame: pd.DataFrame, listed: pd.Series, p: dict) -> list[dict]:
    """Price events for one pair. `listed`: eligible (bool) by day, from crypto_universe; price events count only on
    days the coin is listed, so a thinly traded coin's jumps are not reported as news."""
    close = frame["close"]
    present = close.dropna()
    if present.empty:
        return []
    out = [{"pair": pair, "day": present.index[0].date(), "kind": "first_close", "value": float(present.iloc[0]),
            "detail": None}]
    log_ret = np.log(present / present.shift(1))
    sigma = log_ret.shift(1).rolling(p["move_window"], min_periods=p["move_min_obs"]).std(ddof=1)
    ath = present.cummax()
    prev_ath = ath.shift(1)
    drawdown = present / ath - 1
    last_record = None
    floor = np.log1p(p["move_floor"])
    for i, (day, c) in enumerate(present.items()):
        if i == 0:
            continue
        on = bool(listed.get(day, False))
        # a new highest close, the first after a quiet spell
        if c > prev_ath.iloc[i]:
            if on and i + 1 >= p["record_min_history"] and (last_record is None or (day - last_record).days >= p["record_gap_days"]):
                out.append({"pair": pair, "day": day.date(), "kind": "record_close", "value": float(c), "detail": None})
            last_record = day
        r, s = log_ret.iloc[i], sigma.iloc[i]
        if on and not np.isnan(r) and not np.isnan(s) and abs(r) >= max(floor, p["move_sigmas"] * s):
            out.append({"pair": pair, "day": day.date(), "kind": "big_rise" if r > 0 else "big_fall",
                        "value": float(np.expm1(r)), "detail": None})
        for level in p["drawdowns"]:
            if on and drawdown.iloc[i] <= -level < drawdown.iloc[i - 1]:
                out.append({"pair": pair, "day": day.date(), "kind": f"drawdown_{round(level * 100)}",
                            "value": float(drawdown.iloc[i]), "detail": None})
    return out


def universe_events(pair: str, rows: list[dict], first_close) -> list[dict]:
    out, prev = [], None
    for r in rows:
        if r["eligible"] and (prev is None or not prev["eligible"]):
            out.append({"pair": pair, "day": r["day"], "kind": "listed", "value": None, "detail": None})
        elif not r["eligible"] and prev is not None and prev["eligible"]:
            out.append({"pair": pair, "day": r["day"], "kind": "unlisted", "value": None, "detail": r["reason"]})
        if r["deep_since"] is not None and r["day"] == r["deep_since"] and r["day"] != first_close:
            out.append({"pair": pair, "day": r["day"], "kind": "deep_coverage", "value": None, "detail": None})
        prev = r
    return out


def listing_events(rows: list[dict], quote: str) -> list[dict]:
    """Bitstamp adding a pair, or removing it (or switching its trading off), between two days its list was read."""
    by_day = defaultdict(dict)
    for r in rows:
        by_day[r["day"]][r["pair"]] = r["trading"]
    days = sorted(by_day)
    out = []
    for prev, day in zip(days, days[1:]):
        before, now = by_day[prev], by_day[day]
        for pair in sorted(set(before) | set(now)):
            if not pair.endswith(quote):
                continue
            was, is_ = before.get(pair, False), now.get(pair, False)
            if is_ and not was:
                out.append({"pair": pair, "day": day, "kind": "exchange_added", "value": None, "detail": None})
            elif was and not is_:
                out.append({"pair": pair, "day": day, "kind": "exchange_removed", "value": None,
                            "detail": "trading_off" if pair in now else "delisted"})
    return out


def _terms(words: list[str], ignore_case: bool) -> re.Pattern | None:
    if not words:
        return None
    alt = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{alt})(?!\w)", re.IGNORECASE if ignore_case else 0)


def regulator_news(releases: list[dict], p: dict) -> list[dict]:
    market = _terms(p["market_terms"], ignore_case=True)
    coins = {pair: _terms(words, ignore_case=False) for pair, words in p["coin_terms"].items()}
    out = []
    for r in releases:
        text = f"{r['title']} {r.get('summary') or ''}"
        named = sorted(pair for pair, rx in coins.items() if rx and rx.search(text))
        if not named and not (market and market.search(text)):
            continue
        out.append({"agency": r["agency"], "guid": r["guid"], "day": r["published_at"].date(), "title": r["title"],
                    "link": r["link"], "pairs": named})
    return out


def compute(inputs, as_of):
    p = inputs.params
    quote = p["quote"]
    where, params = ("day <= %s", (as_of,)) if as_of else ("", ())
    frames = {pair: f for pair, f in candles(inputs, as_of).items() if pair.endswith(quote) and len(pair) > len(quote)}
    universe = defaultdict(list)
    for r in inputs.rows("models.crypto_universe_daily", "pair, day, eligible, reason, deep_since", where=where,
                         params=params, order_by="pair, day"):
        universe[r["pair"]].append(r)
    events = []
    for pair, frame in sorted(frames.items()):
        rows = universe.get(pair, [])
        listed = pd.Series({pd.Timestamp(r["day"]): r["eligible"] for r in rows}, dtype=bool)
        mine = coin_events(pair, frame, listed, p)
        first = mine[0]["day"] if mine else None
        events += mine + universe_events(pair, rows, first)
    events += listing_events(inputs.rows("crypto.pair_listing", "pair, day, trading", where=where, params=params,
                                         order_by="day, pair"), quote)
    btc = f"btc{quote}"
    if btc in frames:
        for k, day in HALVINGS.items():
            if as_of is None or day <= as_of:
                events.append({"pair": btc, "day": day, "kind": "halving", "value": float(k), "detail": None})
    seen, unique = set(), []
    for e in sorted(events, key=lambda e: (e["pair"], e["day"], e["kind"])):
        key = (e["pair"], e["day"], e["kind"])
        if key not in seen:
            seen.add(key)
            unique.append(e)
    rwhere, rparams = ("published_at < (%s::date + 1)", (as_of,)) if as_of else ("", ())
    releases = inputs.rows("crypto.regulator_release", "agency, guid, published_at, title, link, summary",
                           where=rwhere, params=rparams, order_by="published_at, agency, guid")
    return {"models.crypto_events": unique, "models.crypto_regulator_news": regulator_news(releases, p)}
