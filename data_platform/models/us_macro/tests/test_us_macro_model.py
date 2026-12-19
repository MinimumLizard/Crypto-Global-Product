"""us_macro: net liquidity, spreads and changes over 12 months by hand; and rows never change when later figures
arrive."""
from __future__ import annotations

import datetime as dt

import pytest

from conftest import model_parameters
from data_platform.models.us_macro import compute as um

P = model_parameters("us_macro")
D = dt.date


class Inputs:
    def __init__(self, obs):
        self.obs, self.params = obs, dict(P)

    def rows(self, dataset, columns="*", where="", params=(), order_by="", group_by=""):
        assert dataset == "macro.observation", dataset
        as_of = params[0] if params else None
        return [{"series": s, "day": d, "value": v} for s in sorted(self.obs) for d, v in sorted(self.obs[s].items())
                if as_of is None or d <= as_of]


def series(out, name):
    return {r["day"]: r["value"] for r in out["models.macro_series"] if r["series"] == name}


OBS = {
    "fed_total_assets": {D(2026, 12, 9): 6_600_000.0, D(2026, 12, 16): 6_610_000.0, D(2026, 12, 23): 6_620_000.0},
    "fed_reverse_repos": {D(2026, 12, 9): 300_000.0, D(2026, 12, 16): 310_000.0, D(2026, 12, 23): 320_000.0},
    # the Treasury's account: the 16th is missing (a holiday, say), so the 15th is used; nothing near the 9th
    "tga": {D(2026, 12, 1): 700_000.0, D(2026, 12, 15): 800_000.0, D(2026, 12, 23): 820_000.0},
    "ust_10y": {D(2026, 12, 17): 4.20, D(2026, 12, 18): 4.22},
    "ust_2y": {D(2026, 12, 17): 3.55, D(2026, 12, 18): 3.60},
    "ust_3m": {D(2026, 12, 18): 3.91},
    "cpi": {D(2025, 11, 30): 300.0, D(2026, 10, 31): 307.0, D(2026, 11, 30): 309.0},
    "unemployment": {D(2026, 11, 30): 4.4},
}


def test_net_liquidity_is_assets_less_the_treasury_account_less_reverse_repos():
    out = um.compute(Inputs(OBS), None)
    net = series(out, "net_liquidity")
    assert net == {D(2026, 12, 16): (6_610_000 - 800_000 - 310_000) * 1e6, D(2026, 12, 23): (6_620_000 - 820_000 - 320_000) * 1e6}
    assert D(2026, 12, 9) not in net              # no Treasury figure within 5 days
    assert series(out, "fed_total_assets")[D(2026, 12, 9)] == 6.6e12


def test_spreads_and_changes_over_twelve_months():
    out = um.compute(Inputs(OBS), None)
    assert series(out, "spread_10y_2y") == {D(2026, 12, 17): pytest.approx(0.65), D(2026, 12, 18): pytest.approx(0.62)}
    assert series(out, "spread_10y_3m") == {D(2026, 12, 18): pytest.approx(0.31)}
    assert series(out, "cpi_yoy") == {D(2026, 11, 30): pytest.approx(3.0)}     # October has no figure a year before
    assert series(out, "unemployment") == {D(2026, 11, 30): 4.4}


def test_rows_never_change_when_later_figures_arrive():
    cut = D(2026, 12, 17)
    before = {(r["series"], r["day"]): r["value"] for r in um.compute(Inputs(OBS), cut)["models.macro_series"]}
    after = {(r["series"], r["day"]): r["value"] for r in um.compute(Inputs(OBS), None)["models.macro_series"]
             if r["day"] <= cut}
    assert before and before == after
