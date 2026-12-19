// Crypto pages' data. Each function authorises one model and reads only through lib/db.ts.
import "server-only";

import type { Viewer } from "../entitlements";
import { readOutput } from "../db";
import { addDays } from "../time";
import { type Result, cappedDate, withModel } from "./common";

export interface MarketDay {
  pair: string;
  day: string;
  close: number;
  ret_1d: number | null;
  ret_7d: number | null;
  ret_30d: number | null;
  ret_1y: number | null;
  ath_close: number;
  ath_day: string;
  drawdown: number;
  days_since_ath: number;
  vol_30d: number | null;
  vol_90d: number | null;
}

export interface UniverseDay {
  pair: string;
  day: string;
  close: number;
  dollar_volume: number;
  med_dollar_volume_30d: number | null;
  active_days_30d: number;
  history_days: number;
  eligible: boolean;
  reason: "excluded_kind" | "short_history" | "inactive" | "thin" | null;
  liquidity_rank: number | null;
  deep: boolean;
  deep_since: string | null;
  listed_since: string | null;
}

export interface CycleDay {
  pair: string;
  day: string;
  close: number;
  sma_50: number | null;
  sma_200: number | null;
  mayer: number | null;
  sma_200w: number | null;
  sma_200w_chg_4w: number | null;
  sma_20w: number | null;
  ema_21w: number | null;
  dist_20w: number | null;
  pi_sma_111: number | null;
  pi_sma_350x2: number | null;
  pi_ema_150: number | null;
  pi_sma_471x0745: number | null;
  last_halving: string | null;
  days_since_halving: number | null;
  roi_since_halving: number | null;
  ret_mtd: number | null;
}

export interface CycleEvent {
  pair: string;
  day: string;
  kind: "pi_top_cross" | "pi_bottom_cross";
  close: number;
}

export interface CycleAnchor {
  pair: string;
  day: string;
  kind: "halving" | "cycle_peak" | "cycle_low";
  epoch: number;
  anchor_day: string;
  anchor_close: number;
  roi: number;
  days_since: number;
  change_from_prior: number | null;
  days_from_prior: number | null;
  provisional: boolean;
}

export interface CycleMonth {
  pair: string;
  month: string;
  day: string;
  close: number;
  ret_month: number | null;
}

export interface TrendDay {
  pair: string;
  day: string;
  fit: "log_regression" | "power_law";
  intercept: number;
  slope: number;
  n_obs: number;
  resid_sd: number;
  close: number;
  fitted: number;
  lower_1: number;
  upper_1: number;
  lower_2: number;
  upper_2: number;
  position: number;
}

type Grant = Parameters<typeof readOutput>[0];

async function latestDay(granted: Grant, table: string, pair: string | null, onOrBefore?: string): Promise<string | null> {
  const where = [pair ? "pair = ?" : null, onOrBefore ? "day <= ?" : null].filter(Boolean).join(" and ");
  const rows = await readOutput<{ day: string }>(granted, table, {
    columns: ["day"],
    where: where || undefined,
    params: [...(pair ? [pair] : []), ...(onOrBefore ? [onOrBefore] : [])],
    orderBy: "day desc",
    limit: 1,
  });
  return rows[0]?.day ?? null;
}

/** Every pair's latest day (on or before `date`), and its last 90 closes for a trend line. */
export async function cryptoOverview(viewer: Viewer, date?: string): Promise<Result<{ day: string | null; latest: MarketDay[]; recent: Record<string, number[]> }>> {
  return withModel(viewer, "crypto_market", async (g) => {
    const day = await latestDay(g, "models.crypto_market_daily", null, cappedDate(g, date));
    if (!day) return { day: null, latest: [], recent: {} };
    const rows = await readOutput<MarketDay>(g, "models.crypto_market_daily", {
      where: "day > ? and day <= ?", params: [addDays(day, -90), day], orderBy: "pair, day",
    });
    const recent: Record<string, number[]> = {};
    const last: Record<string, MarketDay> = {};
    for (const r of rows) {
      (recent[r.pair] ??= []).push(r.close);
      last[r.pair] = r;
    }
    // Only pairs with a close on the latest day: a coin Bitstamp delisted (or whose trading paused) keeps its history
    // but leaves the board rather than showing an old price beside today's.
    return { day, latest: Object.values(last).filter((r) => r.day === day), recent };
  });
}

/** Every collected dollar pair on the latest day (on or before `date`): how much it trades, whether it is listed, its
 * rank and whether the chart library covers it. Keyed by pair. */
export async function cryptoUniverse(viewer: Viewer, date?: string): Promise<Result<{ day: string | null; pairs: Record<string, UniverseDay> }>> {
  return withModel(viewer, "crypto_universe", async (g) => {
    const day = await latestDay(g, "models.crypto_universe_daily", null, cappedDate(g, date));
    if (!day) return { day: null, pairs: {} };
    const rows = await readOutput<UniverseDay>(g, "models.crypto_universe_daily", { where: "day = ?", params: [day] });
    return { day, pairs: Object.fromEntries(rows.map((r) => [r.pair, r])) };
  });
}

/** One pair's latest universe row (its listing, rank and coverage), or null if it has none. */
export async function cryptoUniversePair(viewer: Viewer, pair: string): Promise<Result<UniverseDay | null>> {
  return withModel(viewer, "crypto_universe", async (g) => {
    const rows = await readOutput<UniverseDay>(g, "models.crypto_universe_daily", { where: "pair = ?", params: [pair], orderBy: "day desc", limit: 1 });
    return rows[0] ?? null;
  });
}

/** The coins the chart library covers: daily figures for deep coverage, Sunday figures for every other coin ever
 * listed (decision 0029). Coverage never ends, so each coin has exactly one row on the day each began (deep_since,
 * listed_since); a coin delisted since is still covered. */
export async function chartedPairs(viewer: Viewer): Promise<Result<{ daily: string[]; weekly: string[] }>> {
  return withModel(viewer, "crypto_universe", async (g) => {
    const [deep, listed] = await Promise.all([
      readOutput<{ pair: string }>(g, "models.crypto_universe_daily", { columns: ["pair"], where: "deep and day = deep_since", orderBy: "pair" }),
      readOutput<{ pair: string }>(g, "models.crypto_universe_daily", { columns: ["pair"], where: "day = listed_since", orderBy: "pair" }),
    ]);
    const daily = deep.map((r) => r.pair);
    return { daily, weekly: listed.map((r) => r.pair).filter((p) => !daily.includes(p)) };
  });
}

/** One pair's whole history of prices, returns, drawdowns and volatility. */
export async function cryptoHistory(viewer: Viewer, pair: string): Promise<Result<MarketDay[]>> {
  return withModel(viewer, "crypto_market", (g) =>
    readOutput<MarketDay>(g, "models.crypto_market_daily", { where: "pair = ?", params: [pair], orderBy: "day" }),
  );
}

/** One pair's cycle measures: the daily history (or only the latest day), crossing days, the cycle table as known on
 * the latest day, and the completed months. */
export async function cryptoCycle(viewer: Viewer, pair: string, opts: { date?: string; history?: boolean } = {}): Promise<Result<{
  day: string | null; daily: CycleDay[]; events: CycleEvent[]; anchors: CycleAnchor[]; months: CycleMonth[];
}>> {
  return withModel(viewer, "crypto_cycle", async (g) => {
    const day = await latestDay(g, "models.crypto_cycle_daily", pair, cappedDate(g, opts.date));
    if (!day) return { day: null, daily: [], events: [], anchors: [], months: [] };
    const [daily, events, anchors, months] = await Promise.all([
      readOutput<CycleDay>(g, "models.crypto_cycle_daily", opts.history === false
        ? { where: "pair = ? and day = ?", params: [pair, day] }
        : { where: "pair = ? and day <= ?", params: [pair, day], orderBy: "day" }),
      readOutput<CycleEvent>(g, "models.crypto_cycle_event", { where: "pair = ? and day <= ?", params: [pair, day], orderBy: "day" }),
      readOutput<CycleAnchor>(g, "models.crypto_cycle_anchor", { where: "pair = ? and day = ?", params: [pair, day], orderBy: "epoch, anchor_day" }),
      readOutput<CycleMonth>(g, "models.crypto_cycle_monthly", { where: "pair = ? and day <= ?", params: [pair, day], orderBy: "month" }),
    ]);
    return { day, daily, events, anchors, months };
  });
}

/** Bitcoin's two trend fits, every day to the latest (or only the latest day). */
export async function cryptoTrend(viewer: Viewer, pair: string, opts: { date?: string; history?: boolean } = {}): Promise<Result<{ day: string | null; rows: TrendDay[] }>> {
  return withModel(viewer, "crypto_trend_bands", async (g) => {
    const day = await latestDay(g, "models.crypto_trend_band", pair, cappedDate(g, opts.date));
    if (!day) return { day: null, rows: [] };
    const rows = await readOutput<TrendDay>(g, "models.crypto_trend_band", opts.history === false
      ? { where: "pair = ? and day = ?", params: [pair, day], orderBy: "fit" }
      : { where: "pair = ? and day <= ?", params: [pair, day], orderBy: "fit, day" });
    return { day, rows };
  });
}

export interface MarketCapCoin {
  cmc_id: number;
  day: string;
  rank: number;
  symbol: string;
  name: string;
  sector: string;
  kind: "coin" | "stablecoin" | "pegged";
  price: number;
  market_cap: number | null;
  share: number | null;
  fully_diluted_market_cap: number | null;
  volume_24h: number | null;
  circulating_supply: number | null;
  max_supply: number | null;
  ret_24h: number | null;
  ret_7d: number | null;
  ret_30d: number | null;
  pair: string | null;
}

export interface MarketTotals {
  day: string;
  coins: number;
  total_market_cap: number;
  total_volume_24h: number;
  btc_share: number | null;
  eth_share: number | null;
  stablecoin_share: number | null;
  top10_share: number | null;
}

export interface SectorCap {
  day: string;
  sector: string;
  coins: number;
  market_cap: number;
  share: number;
  ret_24h: number | null;
  ret_7d: number | null;
}

/** The whole market on the latest snapshot day: totals, sectors by size, and the largest `limit` coins (all if
 * omitted). Empty until CoinMarketCap's collector is switched on. */
export async function cryptoMarketCaps(viewer: Viewer, opts: { limit?: number; date?: string } = {}): Promise<Result<{
  day: string | null; totals: MarketTotals | null; sectors: SectorCap[]; coins: MarketCapCoin[]; history: MarketTotals[];
}>> {
  return withModel(viewer, "crypto_marketcap", async (g) => {
    const day = await latestDay(g, "models.crypto_market_totals", null, cappedDate(g, opts.date));
    if (!day) return { day: null, totals: null, sectors: [], coins: [], history: [] };
    const [totals, sectors, coins, history] = await Promise.all([
      readOutput<MarketTotals>(g, "models.crypto_market_totals", { where: "day = ?", params: [day] }),
      readOutput<SectorCap>(g, "models.crypto_sector_caps", { where: "day = ?", params: [day], orderBy: "market_cap desc" }),
      readOutput<MarketCapCoin>(g, "models.crypto_marketcap_daily", { where: "day = ?", params: [day], orderBy: "rank", limit: opts.limit ?? 1000 }),
      readOutput<MarketTotals>(g, "models.crypto_market_totals", { where: "day <= ?", params: [day], orderBy: "day" }),
    ]);
    return { day, totals: totals[0] ?? null, sectors, coins, history };
  });
}

/** The latest market capitalisation of every coin that has a Bitstamp pair, keyed by pair (for the markets table). */
export async function cryptoPairCaps(viewer: Viewer): Promise<Result<Record<string, MarketCapCoin>>> {
  return withModel(viewer, "crypto_marketcap", async (g) => {
    const day = await latestDay(g, "models.crypto_market_totals", null, cappedDate(g, undefined));
    if (!day) return {};
    const rows = await readOutput<MarketCapCoin>(g, "models.crypto_marketcap_daily", { where: "day = ? and pair is not null", params: [day] });
    return Object.fromEntries(rows.map((r) => [r.pair!, r]));
  });
}

export type EventKind = "first_close" | "listed" | "unlisted" | "deep_coverage" | "record_close" | "big_rise" | "big_fall"
  | "drawdown_50" | "drawdown_75" | "exchange_added" | "exchange_removed" | "halving";

export interface CoinEvent {
  pair: string;
  day: string;
  kind: EventKind;
  value: number | null;
  detail: string | null;
}

export interface RegulatorNews {
  agency: string;
  guid: string;
  day: string;
  title: string;
  link: string;
  pairs: string[];
}

/** Coin events, newest first: one coin's (pair), or every coin's of the given kinds since a day. */
export async function cryptoEvents(viewer: Viewer, opts: { pair?: string; since?: string; kinds?: EventKind[]; limit?: number } = {}): Promise<Result<CoinEvent[]>> {
  return withModel(viewer, "crypto_events", (g) => {
    const where: string[] = [];
    const params: unknown[] = [];
    if (opts.pair) { where.push("pair = ?"); params.push(opts.pair); }
    if (opts.since) { where.push("day >= ?"); params.push(opts.since); }
    if (opts.kinds?.length) { where.push("kind = any(?)"); params.push(opts.kinds); }
    return readOutput<CoinEvent>(g, "models.crypto_events", { where: where.join(" and ") || undefined, params, orderBy: "day desc, pair, kind", limit: opts.limit ?? 20 });
  });
}

/** US regulators' releases about crypto-assets, newest first: those naming one coin (pair), or all. */
export async function regulatorNews(viewer: Viewer, opts: { pair?: string; limit?: number } = {}): Promise<Result<RegulatorNews[]>> {
  return withModel(viewer, "crypto_events", (g) =>
    readOutput<RegulatorNews>(g, "models.crypto_regulator_news", {
      where: opts.pair ? "? = any(pairs)" : undefined, params: opts.pair ? [opts.pair] : [], orderBy: "day desc, guid", limit: opts.limit ?? 5,
    }));
}

export interface BreadthDay {
  day: string;
  coins: number;
  above_50d: number | null;
  n_50d: number;
  above_200d: number | null;
  n_200d: number;
  up_30d: number | null;
  n_up_30d: number;
  ahead_btc_90d: number | null;
  n_ahead_btc_90d: number;
  avg_corr_btc_90d: number | null;
}

export interface SectorIndexDay { sector: string; day: string; level: number; members: number; ret_1d: number | null }
export interface CorrelationCell { day: string; pair_a: string; pair_b: string; corr: number }

/** Breadth across the listed coins, every day, or only the latest day (model crypto_breadth; a free visitor sees it a
 * week late). */
export async function cryptoBreadth(viewer: Viewer, opts: { latest?: boolean } = {}): Promise<Result<BreadthDay[]>> {
  return withModel(viewer, "crypto_breadth", (g) => readOutput<BreadthDay>(g, "models.crypto_breadth_daily",
    opts.latest ? { orderBy: "day desc", limit: 1 } : { orderBy: "day" }));
}

/** Every sector's equal-weighted index (and "all"), every day. */
export async function sectorIndices(viewer: Viewer): Promise<Result<SectorIndexDay[]>> {
  return withModel(viewer, "crypto_breadth", (g) =>
    readOutput<SectorIndexDay>(g, "models.crypto_sector_index", { orderBy: "sector, day" }));
}

/** The latest Sunday's correlation table of the most traded listed coins. */
export async function correlationTable(viewer: Viewer): Promise<Result<{ day: string | null; cells: CorrelationCell[] }>> {
  return withModel(viewer, "crypto_breadth", async (g) => {
    const day = await latestDay(g, "models.crypto_correlation", null);
    if (!day) return { day: null, cells: [] };
    return { day, cells: await readOutput<CorrelationCell>(g, "models.crypto_correlation", { where: "day = ?", params: [day] }) };
  });
}
