"""crypto_universe: which coins trade enough to be listed beside the others, day by day, from the candles alone.

For every pair priced in US dollars and every day it has a candle: its dollar volume, the median of the last 30 days'
dollar volume, how many of those days had a trade, how long its history is, whether it passes every listing rule,
its rank by dollar volume among the coins that do, and whether the chart library covers it ("deep coverage").
Every value for day D uses candles up to D only. See METHOD.md."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .._lib.crypto import candles

WINDOW = 30


def pair_frame(frame: pd.DataFrame, excluded: bool, p: dict) -> pd.DataFrame:
    """One pair's daily measures and its listing rule, before ranking. Rows only for days with a candle."""
    present = frame["close"].notna()
    # A calendar day without a candle had no trade: zero dollar volume, not an unknown one.
    dollar = (frame["volume"] * frame["close"]).where(present, 0.0)
    traded = ((frame["volume"] > 0) & present).astype(int)
    out = pd.DataFrame(index=frame.index)
    out["close"] = frame["close"]
    out["dollar_volume"] = dollar
    out["med_dollar_volume_30d"] = dollar.rolling(WINDOW, min_periods=WINDOW).median()
    out["active_days_30d"] = traded.rolling(WINDOW, min_periods=1).sum().astype(int)
    out["history_days"] = np.arange(1, len(frame) + 1)
    reason = pd.Series(None, index=frame.index, dtype=object)
    thin = ~(out["med_dollar_volume_30d"] >= p["min_median_dollar_volume_30d"])     # NaN counts as thin
    reason[thin] = "thin"
    reason[out["active_days_30d"] < p["min_active_days_30d"]] = "inactive"
    reason[out["history_days"] < p["min_history_days"]] = "short_history"
    if excluded:
        reason[:] = "excluded_kind"
    out["reason"] = reason
    return out[present]


def compute(inputs, as_of):
    p = inputs.params
    quote = p["quote"]
    excluded = set(p["excluded_bases"])
    core = set(p["core_pairs"])
    frames: dict[str, pd.DataFrame] = {}
    for pair, frame in sorted(candles(inputs, as_of).items()):
        if not pair.endswith(quote) or len(pair) == len(quote):
            continue
        base = pair[: -len(quote)]
        frames[pair] = pair_frame(frame, base in excluded, p)
    if not frames:
        return {"models.crypto_universe_daily": []}

    # Rank, per day, the eligible coins by their 30-day median dollar volume (largest first; ties by pair name).
    pairs = sorted(frames)
    wide = pd.DataFrame({pair: frames[pair]["med_dollar_volume_30d"].where(frames[pair]["reason"].isna())
                         for pair in pairs})
    ranks = wide.rank(axis=1, ascending=False, method="first")

    # Deep coverage: a core pair from its first day; any other pair from the first month-end on which it ranked
    # within the top deep_top_n. It never leaves (so the chart library never deletes rows it once published).
    month_end = ranks.index.is_month_end
    top = (ranks <= p["deep_top_n"]) & month_end[:, None]
    rows = []
    for pair in pairs:
        f = frames[pair]
        r = ranks[pair].reindex(f.index)
        listed_days = f.index[f["reason"].isna().to_numpy()]
        first_listed = listed_days[0] if len(listed_days) else None
        if pair in core:
            since = f.index[0]
        else:
            hits = top.index[top[pair].to_numpy()]
            since = hits[0] if len(hits) else None
        for day, row in zip(f.index, f.itertuples(index=False)):
            rank = r.loc[day]
            eligible = not isinstance(row.reason, str)
            deep = since is not None and day >= since
            med = row.med_dollar_volume_30d
            rows.append({
                "pair": pair, "day": day.date(), "close": float(row.close),
                "dollar_volume": float(row.dollar_volume),
                "med_dollar_volume_30d": None if np.isnan(med) else float(med),
                "active_days_30d": int(row.active_days_30d), "history_days": int(row.history_days),
                "eligible": eligible, "reason": None if eligible else row.reason,
                "liquidity_rank": int(rank) if eligible else None,
                "deep": deep, "deep_since": since.date() if deep else None,
                "listed_since": first_listed.date() if first_listed is not None and day >= first_listed else None,
            })
    return {"models.crypto_universe_daily": rows}
