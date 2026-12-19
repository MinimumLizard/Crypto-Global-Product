// How the markets pages arrange the coins: which are listed in the main table and in what order, which are traded too
// thinly to sit beside them, which are stablecoins or pegged tokens, and the sector summary. Pure functions over the
// free models' rows (crypto_market, crypto_universe), so they are tested without a database. Nothing here ranks coins
// by merit: the order is how much each trades on our price source (decision 0028).
import { CORE_PAIRS, type CryptoAsset, SECTORS, assetByPair, floats } from "./crypto-display";
import type { MarketDay, UniverseDay } from "./data/crypto";

export interface MarketRow extends MarketDay {
  asset: CryptoAsset;
  universe: UniverseDay | null;
}

export interface MarketBoard {
  listed: MarketRow[]; // floating coins priced in dollars that pass the listing rules, most traded first
  thin: MarketRow[]; // floating coins priced in dollars that do not (yet), with the reason
  pegged: MarketRow[]; // stablecoins and tokens pegged to gold
  crosses: MarketRow[]; // pairs priced in bitcoin (ETH/BTC)
  ranked: boolean; // false when the coin universe has not been computed: the table falls back to the core order
}

const coreOrder = (r: MarketRow) => {
  const i = CORE_PAIRS.indexOf(r.pair);
  return i < 0 ? CORE_PAIRS.length : i;
};

/** Arrange the latest rows. `universe` is null when crypto_universe has no rows (or cannot be read). */
export function board(latest: MarketDay[], universe: Record<string, UniverseDay> | null): MarketBoard {
  const rows: MarketRow[] = [];
  for (const r of latest) {
    const asset = assetByPair(r.pair);
    if (asset && asset.kind !== "fiat") rows.push({ ...r, asset, universe: universe?.[r.pair] ?? null });
  }
  const usd = rows.filter((r) => r.asset.quote === "USD");
  const coins = usd.filter((r) => floats(r.asset));
  const byName = (a: MarketRow, b: MarketRow) => a.asset.name.localeCompare(b.asset.name);
  const pegged = usd.filter((r) => !floats(r.asset)).sort(byName);
  const crosses = rows.filter((r) => r.asset.quote === "BTC");
  if (!universe || Object.keys(universe).length === 0) {
    const listed = [...coins].sort((a, b) => coreOrder(a) - coreOrder(b) || byName(a, b));
    return { listed, thin: [], pegged, crosses, ranked: false };
  }
  const listed = coins.filter((r) => r.universe?.eligible)
    .sort((a, b) => (a.universe!.liquidity_rank ?? 1e9) - (b.universe!.liquidity_rank ?? 1e9));
  const thin = coins.filter((r) => !r.universe?.eligible)
    .sort((a, b) => (b.universe?.med_dollar_volume_30d ?? -1) - (a.universe?.med_dollar_volume_30d ?? -1) || byName(a, b));
  return { listed, thin, pegged, crosses, ranked: true };
}

export interface SectorSummary {
  sector: string;
  count: number;
  up1d: number; // how many rose on the day
  median1d: number | null;
  median7d: number | null;
  median30d: number | null;
  largest: MarketRow; // the most traded coin in the sector
}

export function median(values: (number | null | undefined)[]): number | null {
  const v = values.filter((x): x is number => typeof x === "number" && Number.isFinite(x)).sort((a, b) => a - b);
  if (!v.length) return null;
  const m = Math.floor(v.length / 2);
  return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
}

/** Per sector: how many listed coins, how many rose today, and the median coin's change over a day, a week and a
 * month (the median, so one coin's jump does not speak for the sector). Largest sectors first. */
export function sectors(listed: MarketRow[]): SectorSummary[] {
  const groups = new Map<string, MarketRow[]>();
  for (const r of listed) {
    const list = groups.get(r.asset.sector) ?? [];
    list.push(r);
    groups.set(r.asset.sector, list);
  }
  const order = (s: string) => {
    const i = SECTORS.indexOf(s);
    return i < 0 ? SECTORS.length : i;
  };
  return [...groups.entries()]
    .map(([sector, rows]) => ({
      sector,
      count: rows.length,
      up1d: rows.filter((r) => (r.ret_1d ?? 0) > 0).length,
      median1d: median(rows.map((r) => r.ret_1d)),
      median7d: median(rows.map((r) => r.ret_7d)),
      median30d: median(rows.map((r) => r.ret_30d)),
      largest: rows[0],
    }))
    .sort((a, b) => b.count - a.count || order(a.sector) - order(b.sector));
}

/** How many listed coins rose, fell or did not move on the day. */
export function breadth(listed: MarketRow[]): { up: number; down: number; flat: number } {
  let up = 0;
  let down = 0;
  let flat = 0;
  for (const r of listed) {
    if (r.ret_1d == null) continue;
    if (r.ret_1d > 0) up++;
    else if (r.ret_1d < 0) down++;
    else flat++;
  }
  return { up, down, flat };
}

/** A stablecoin's or pegged token's distance from its peg, as a fraction (for dollar stablecoins only: 1 USD). */
export function fromPeg(row: MarketRow): number | null {
  if (row.asset.kind !== "stablecoin" || row.asset.base.startsWith("eur")) return null;
  return row.close / 1 - 1;
}
