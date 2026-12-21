"""us_macro: the US macro series the macro charts show, from the agencies' own figures. See METHOD.md.

Balances are stored in US dollars, yields and their spreads in percent (percentage points), consumer prices as the
change over 12 months in percent, unemployment in percent. Every value for day D uses figures dated D or earlier, so
it does not change when later figures arrive (a revised figure is recorded by the collector, never written over).
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

MILLION = 1e6
COPIED = ("ust_1m", "ust_6w", "ust_2m", "ust_3m", "ust_4m", "ust_6m", "ust_1y", "ust_2y", "ust_3y", "ust_5y",
          "ust_7y", "ust_10y", "ust_20y", "ust_30y", "unemployment")


def _months_back(day: dt.date, n: int) -> tuple[int, int]:
    m = day.year * 12 + day.month - 1 - n
    return m // 12, m % 12 + 1


def compute(inputs, as_of):
    p = inputs.params
    where, params = ("day <= %s", (as_of,)) if as_of else ("", ())
    obs: dict[str, dict[dt.date, float]] = defaultdict(dict)
    for r in inputs.rows("macro.observation", "series, day, value", where=where, params=params, order_by="series, day"):
        obs[r["series"]][r["day"]] = float(r["value"])
    out = []

    def put(series, day, value):
        out.append({"series": series, "day": day, "value": float(value)})

    assets, rrp, tga = obs.get("fed_total_assets", {}), obs.get("fed_reverse_repos", {}), obs.get("tga", {})
    tga_days = sorted(tga)
    for day in sorted(assets):
        put("fed_total_assets", day, assets[day] * MILLION)
        if day in rrp:
            put("fed_reverse_repos", day, rrp[day] * MILLION)
        lag = [d for d in tga_days if day - dt.timedelta(days=p["tga_max_lag_days"]) <= d <= day]
        if day in rrp and lag:
            put("tga_wednesday", day, tga[lag[-1]] * MILLION)
            put("net_liquidity", day, (assets[day] - tga[lag[-1]] - rrp[day]) * MILLION)
    for day in tga_days:
        put("tga", day, tga[day] * MILLION)

    for series in COPIED:
        for day, v in sorted(obs.get(series, {}).items()):
            put(series, day, v)
    for long, short in p["spreads"]:
        a, b = obs.get(long, {}), obs.get(short, {})
        for day in sorted(set(a) & set(b)):
            put(f"spread_{long.removeprefix('ust_')}_{short.removeprefix('ust_')}", day, a[day] - b[day])

    for series in p["yoy"]:
        s = obs.get(series, {})
        by_month = {(d.year, d.month): v for d, v in s.items()}
        for day, v in sorted(s.items()):
            base = by_month.get(_months_back(day, 12))
            if base:
                put(f"{series}_yoy", day, (v / base - 1) * 100)
    return {"models.macro_series": out}
