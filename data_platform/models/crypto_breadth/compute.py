"""crypto_breadth: how widely the listed coins move together. See METHOD.md.

Three outputs, all from Bitstamp's daily closes and the coin universe's list of listed coins (crypto_universe):
- breadth, daily: the share of listed coins above their 50- and 200-day averages, up over 30 days, and ahead of
  bitcoin over 90 days; and the listed coins' average 90-day correlation with bitcoin;
- sector indices, daily: an equal-weighted index of each sector's listed coins (and of all of them), from 100;
- a correlation table, on Sundays: every pair of the 20 most traded listed coins, 90-day correlation.

Everything is trailing, so a row for day D never changes when later days arrive. The one exception is a coin's
sector, which comes from the coin register as it stands: if the register moves a coin to another sector, that sector's
history is recomputed (the framework keeps the old rows as revisions).
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

import numpy as np
import pandas as pd

from .._lib.crypto import closes, day_filter, sma


def _universe(inputs, as_of):
    where, params = day_filter(as_of)
    eligible: dict[str, list] = defaultdict(list)
    ranks: dict = {}
    for r in inputs.rows("models.crypto_universe_daily", "pair, day, eligible, liquidity_rank", where=where,
                         params=params, order_by="pair, day"):
        eligible[r["pair"]].append((r["day"], bool(r["eligible"])))
        if r["eligible"] and r["liquidity_rank"] is not None:
            ranks[(r["pair"], r["day"])] = r["liquidity_rank"]
    frame = pd.DataFrame({p: pd.Series({pd.Timestamp(d): e for d, e in rows}, dtype=bool)
                          for p, rows in eligible.items()})
    return frame, ranks


def _share(condition: pd.DataFrame, measurable: pd.DataFrame, min_coins: int) -> tuple[pd.Series, pd.Series]:
    n = measurable.sum(axis=1)
    share = (condition & measurable).sum(axis=1) / n.where(n >= min_coins)
    return share, n


def breadth(prices: pd.DataFrame, listed: pd.DataFrame, p: dict) -> list[dict]:
    btc = p["btc"]
    on = listed.reindex(index=prices.index, columns=prices.columns).fillna(False).astype(bool)
    has = prices.notna()
    out = pd.DataFrame(index=prices.index)
    out["coins"] = (on & has).sum(axis=1)
    for n in p["averages"]:
        avg = prices.apply(lambda s: sma(s, n))
        share, count = _share(prices > avg, on & has & avg.notna(), p["min_coins"])
        out[f"above_{n}d"], out[f"n_{n}d"] = share, count
    back = prices.shift(p["up_days"])
    out["up_30d"], out["n_up_30d"] = _share(prices > back, on & has & back.notna(), p["min_coins"])
    others = [c for c in prices.columns if c != btc]
    if btc in prices:
        change = prices / prices.shift(p["versus_btc_days"]) - 1
        ahead = change[others].gt(change[btc], axis=0)
        measurable = on[others] & change[others].notna() & change[btc].notna().to_numpy()[:, None]
        out["ahead_btc_90d"], out["n_ahead_btc_90d"] = _share(ahead, measurable, p["min_coins"])
        logret = np.log(prices).diff()
        corr = logret[others].rolling(p["corr_days"], min_periods=p["corr_min_obs"]).corr(logret[btc])
        usable = on[others] & corr.notna()
        n = usable.sum(axis=1)
        out["avg_corr_btc_90d"] = corr.where(usable).sum(axis=1) / n.where(n >= p["min_coins"])
    else:
        out["ahead_btc_90d"] = out["avg_corr_btc_90d"] = np.nan
        out["n_ahead_btc_90d"] = 0
    out = out[out["coins"] > 0]
    rows = []
    for day, r in out.iterrows():
        row = {"day": day.date(), "coins": int(r["coins"])}
        for c in ("above_50d", "above_200d", "up_30d", "ahead_btc_90d", "avg_corr_btc_90d"):
            v = r.get(c)
            row[c] = None if v is None or pd.isna(v) else float(v)
        for c in ("n_50d", "n_200d", "n_up_30d", "n_ahead_btc_90d"):
            row[c] = int(r.get(c, 0) or 0)
        rows.append(row)
    return rows


def sector_indices(prices: pd.DataFrame, listed: pd.DataFrame, sectors: dict[str, str], p: dict) -> list[dict]:
    """Each day's change of a sector's index is the plain average of the day's change of the coins that were listed
    the day before and have both closes. The index starts at 100 on the first day with enough such coins."""
    on_before = listed.reindex(index=prices.index, columns=prices.columns).fillna(False).astype(bool).shift(1,
                                                                                                         fill_value=False)
    ret = prices / prices.shift(1) - 1
    usable = on_before & ret.notna()
    groups = defaultdict(list)
    for pair in prices.columns:
        groups["all"].append(pair)             # every listed coin, named in the register or not (yet)
        if pair in sectors:
            groups[sectors[pair]].append(pair)
    rows = []
    for sector, members in sorted(groups.items()):
        u = usable[members]
        n = u.sum(axis=1)
        mean = ret[members].where(u).sum(axis=1) / n.where(n > 0)
        enough = n >= p["sector_min_members"]
        if not enough.any():
            continue
        start = enough.idxmax()
        level = 100.0
        for day in prices.index[prices.index >= start]:
            if day > start:
                if not enough[day]:
                    # too few coins to measure the day: the index is not shown and resumes unchanged
                    continue
                level *= 1 + float(mean[day])
            rows.append({"sector": sector, "day": day.date(), "level": level, "members": int(n[day]),
                         "ret_1d": None if day == start else float(mean[day])})
    return rows


def correlation_table(prices: pd.DataFrame, ranks: dict, p: dict) -> list[dict]:
    logret = np.log(prices).diff()
    by_day = defaultdict(list)
    for (pair, day), rank in ranks.items():
        by_day[day].append((rank, pair))
    rows = []
    for day in sorted(by_day):
        if day.weekday() != 6:
            continue
        top = [pair for _, pair in sorted(by_day[day])[: p["matrix_top_n"]] if pair in logret]
        ts = pd.Timestamp(day)
        window = logret.loc[:ts, top].tail(p["corr_days"])
        if len(top) < 2 or len(window) < p["corr_min_obs"]:
            continue
        corr = window.corr(min_periods=p["corr_min_obs"])
        for i, a in enumerate(top):
            for b in top[i + 1:]:
                v = corr.at[a, b]
                if pd.notna(v):
                    rows.append({"day": day, "pair_a": a, "pair_b": b, "corr": float(v)})
    return rows


def compute(inputs, as_of: dt.date | None):
    p = inputs.params
    quote = p["quote"]
    series = {k: s for k, s in closes(inputs, as_of).items() if k.endswith(quote) and len(k) > len(quote)}
    empty = {"models.crypto_breadth_daily": [], "models.crypto_sector_index": [], "models.crypto_correlation": []}
    if not series:
        return empty
    prices = pd.DataFrame(series).sort_index()
    prices = prices.asfreq("D")
    listed, ranks = _universe(inputs, as_of)
    if listed.empty:
        return empty
    register = {r["symbol"]: r for r in inputs.rows("crypto.asset_register", "symbol, sector, kind")}
    sectors = {pair: register[pair[: -len(quote)]]["sector"] for pair in prices.columns
               if pair[: -len(quote)] in register and register[pair[: -len(quote)]]["kind"] == "coin"}
    return {
        "models.crypto_breadth_daily": breadth(prices, listed, p),
        "models.crypto_sector_index": sector_indices(prices, listed, sectors, p),
        "models.crypto_correlation": correlation_table(prices, ranks, p),
    }
