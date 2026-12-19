// The crypto pages' coins: which pair is which coin, its name and sector, and how its prices are written.
//
// Coins are no longer typed in here (decision 0028). The collector discovers every pair Bitstamp prices in US dollars,
// and a coin is identified from its pair alone: btcusd is the coin "btc" priced in "usd". Names, sectors and kinds come
// from the coin register (config/crypto_assets.yaml, exported to generated/crypto-assets.json). A coin the register does
// not name yet still has a page, under its ticker, in the sector "other". Which coins are listed, and in what order, is
// decided by the data (lib/markets.ts), never by this file.
import register from "./generated/crypto-assets.json";
import { num } from "./format";

export type Kind = "coin" | "stablecoin" | "pegged" | "fiat";

export interface CryptoAsset {
  slug: string; // the page address: /crypto/<slug>
  pair: string; // Bitstamp's url_symbol, as stored by the collector
  base: string; // the coin's symbol in lower case
  label: string; // the market as Bitstamp names it, e.g. "BTC/USD"
  quote: "USD" | "BTC";
  name: string; // the coin's name (for a pair priced in bitcoin, the coin's own name: see coinName)
  sector: string;
  kind: Kind;
  core: boolean; // one of the ten majors the site is built on, or ETH/BTC
  cycle: boolean; // priced in dollars (crypto_cycle covers dollar pairs in deep coverage)
}

interface Entry { name: string; sector: string; kind: string }
const ASSETS = register.assets as Record<string, Entry>;
export const SECTORS: string[] = register.sectors;

// The ten majors and ETH/BTC (the collector's parse.CORE_PAIRS): always collected, always charted.
export const CORE_PAIRS = ["btcusd", "ethusd", "xrpusd", "solusd", "adausd", "dogeusd", "linkusd", "avaxusd", "ltcusd", "dotusd", "ethbtc"];
const SYMBOL = /^[a-z0-9]{1,15}$/;

function make(base: string, quote: "USD" | "BTC"): CryptoAsset {
  const pair = `${base}${quote.toLowerCase()}`;
  const entry = ASSETS[base];
  return {
    slug: quote === "USD" ? base : pair,
    pair,
    base,
    label: `${base.toUpperCase()}/${quote}`,
    quote,
    name: entry?.name ?? base.toUpperCase(),
    sector: entry?.sector ?? "other",
    kind: (entry?.kind as Kind) ?? "coin",
    core: CORE_PAIRS.includes(pair),
    cycle: quote === "USD",
  };
}

/** The coin behind a stored pair: any pair priced in US dollars, and ETH/BTC. */
export function assetByPair(pair: string): CryptoAsset | undefined {
  if (pair.endsWith("usd") && pair.length > 3 && SYMBOL.test(pair.slice(0, -3))) return make(pair.slice(0, -3), "USD");
  if (CORE_PAIRS.includes(pair) && pair.endsWith("btc")) return make(pair.slice(0, -3), "BTC");
  return undefined;
}

/** The coin behind a page address: /crypto/sol is SOL in dollars; /crypto/ethbtc is ETH in bitcoin. The page itself
 * decides whether there is data for it (an address for a coin we have never collected is a 404). */
export function assetBySlug(slug: string): CryptoAsset | undefined {
  if (!SYMBOL.test(slug)) return undefined;
  if (CORE_PAIRS.includes(slug) && slug.endsWith("btc")) return make(slug.slice(0, -3), "BTC"); // only ETH/BTC is collected
  if (slug.endsWith("usd") && slug.length > 3 && !ASSETS[slug]) return undefined; // "btcusd" is not a page; "btc" is
  return make(slug, "USD");
}

/** The core assets, in the site's long-standing order (for the few places that need a fixed list). */
export const CRYPTO_ASSETS: CryptoAsset[] = CORE_PAIRS.map((p) => assetByPair(p)!);

/** Whether a coin is a freely floating crypto-asset (stablecoins, gold tokens and currencies are listed apart). */
export function floats(asset: CryptoAsset): boolean {
  return asset.kind === "coin";
}

/** A price in its quote currency: "$81,384.63", "$0.2191", "$0.00001234", "0.02946 BTC". Below a cent, four
 * significant figures, so coins priced in millionths of a dollar still show their moves. */
export function price(v: number | null | undefined, quote: "USD" | "BTC" = "USD"): string {
  if (typeof v !== "number" || !Number.isFinite(v)) return num(v);
  if (quote === "BTC") return `${num(v, 5)} BTC`;
  if (v >= 1) return `$${num(v, 2)}`;
  if (v >= 0.01) return `$${num(v, 4)}`;
  if (v <= 0) return `$${num(v, 2)}`;
  const dp = Math.min(12, 3 - Math.floor(Math.log10(v)));
  return `$${num(v, dp)}`;
}

/** US dollars in short form: "$1.55T", "$1.2M", "$48K", "$950". */
export function dollars(v: number | null | undefined): string {
  if (typeof v !== "number" || !Number.isFinite(v)) return num(v);
  const a = Math.abs(v);
  if (a >= 1e12) return `$${num(v / 1e12, 2)}T`;
  if (a >= 1e9) return `$${num(v / 1e9, 1)}B`;
  if (a >= 1e6) return `$${num(v / 1e6, 1)}M`;
  if (a >= 1e3) return `$${num(v / 1e3, 0)}K`;
  return `$${num(v, 0)}`;
}

/** The name a page shows for a pair: the coin's name, or "Ether in bitcoin" for a pair priced in bitcoin. */
export function coinName(asset: CryptoAsset, t: (key: "crypto.inBitcoinName", values: { name: string }) => string): string {
  return asset.quote === "USD" ? asset.name : t("crypto.inBitcoinName", { name: asset.name });
}

/** A large count in short form: "19.9M", "1.2B", "845K", "950". */
export function compact(v: number | null | undefined): string {
  return dollars(v).replace("$", "");
}

/** Dollars for very large totals: "$3.21T" (the same as dollars(), kept for the places that show totals). */
export const bigDollars = dollars;
