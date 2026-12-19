import { describe, expect, test } from "vitest";

import type { MarketDay, UniverseDay } from "@/lib/data/crypto";
import { board, breadth, fromPeg, median, sectors } from "@/lib/markets";

const day = "2026-12-18";
const m = (pair: string, close: number, r1: number | null = 0.01, r7: number | null = 0.05): MarketDay => ({
  pair, day, close, ret_1d: r1, ret_7d: r7, ret_30d: r7, ret_1y: null, ath_close: close, ath_day: day, drawdown: 0,
  days_since_ath: 0, vol_30d: null, vol_90d: null,
});
const u = (pair: string, rank: number | null, reason: UniverseDay["reason"] = null, med = 1e6): UniverseDay => ({
  pair, day, close: 1, dollar_volume: med, med_dollar_volume_30d: med, active_days_30d: 30, history_days: 400,
  eligible: rank !== null, reason, liquidity_rank: rank, deep: rank !== null && rank <= 2, deep_since: null, listed_since: null,
});

const latest = [
  m("btcusd", 90000, 0.02), m("ethusd", 3000, -0.01), m("solusd", 150, 0.03, 0.1), m("uniusd", 8, 0.0, -0.02),
  m("pepeusd", 0.00001, 0.4), m("zzzusd", 2, null), m("usdcusd", 0.9995), m("paxgusd", 4100), m("ethbtc", 0.033),
  m("eurusd", 1.17),
];
const universe = Object.fromEntries([
  u("btcusd", 1), u("ethusd", 2), u("solusd", 3), u("uniusd", 4), u("pepeusd", null, "thin", 900),
  u("zzzusd", null, "short_history", 50_000), u("usdcusd", null, "excluded_kind"), u("paxgusd", null, "excluded_kind"),
].map((r) => [r.pair, r]));

describe("the markets board", () => {
  test("lists the coins that pass the rules, most traded first, and sets the rest apart", () => {
    const b = board(latest, universe);
    expect(b.ranked).toBe(true);
    expect(b.listed.map((r) => r.pair)).toEqual(["btcusd", "ethusd", "solusd", "uniusd"]);
    expect(b.thin.map((r) => r.pair)).toEqual(["zzzusd", "pepeusd"]); // the busier first
    expect(b.pegged.map((r) => r.pair)).toEqual(["paxgusd", "usdcusd"]); // by name: PAX Gold, USD Coin
    expect(b.crosses.map((r) => r.pair)).toEqual(["ethbtc"]);
    expect([...b.listed, ...b.thin, ...b.pegged, ...b.crosses].some((r) => r.pair === "eurusd")).toBe(false);
  });

  test("falls back to the core order when the ranking has not been computed", () => {
    const b = board(latest, null);
    expect(b.ranked).toBe(false);
    expect(b.listed.slice(0, 3).map((r) => r.pair)).toEqual(["btcusd", "ethusd", "solusd"]);
    expect(b.listed.map((r) => r.pair)).toContain("pepeusd"); // nothing is hidden without the rules
    expect(b.thin).toEqual([]);
  });

  test("summarises sectors by their middle coin, and counts the day's rises and falls", () => {
    const b = board(latest, universe);
    const s = sectors(b.listed);
    expect(s[0]).toMatchObject({ sector: "platforms", count: 2, up1d: 1 });
    expect(s[0].median1d).toBeCloseTo(0.01); // ETH −1%, SOL +3%: the middle of the two
    expect(s[0].largest.pair).toBe("ethusd");
    expect(breadth(b.listed)).toEqual({ up: 2, down: 1, flat: 1 });
  });

  test("a dollar stablecoin's distance from its peg", () => {
    const b = board(latest, universe);
    expect(fromPeg(b.pegged.find((r) => r.pair === "usdcusd")!)).toBeCloseTo(-0.0005);
    expect(fromPeg(b.pegged.find((r) => r.pair === "paxgusd")!)).toBeNull(); // gold has no $1 peg
  });

  test("median", () => {
    expect(median([3, 1, 2])).toBe(2);
    expect(median([4, 1, null, 2, 3])).toBe(2.5);
    expect(median([])).toBeNull();
  });
});
