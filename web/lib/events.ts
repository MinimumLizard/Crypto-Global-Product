// How a coin event (model crypto_events) reads: one plain sentence, shared by the pages and the weekly e-mail.
// Events describe what happened; none says what to do or what comes next.
import { assetByPair, price } from "./crypto-display";
import type { CoinEvent, EventKind } from "./data/crypto";
import { percent } from "./format";

// The feeds leave out each coin's first close on our source: it marks where the history starts, not news.
export const FEED_KINDS: EventKind[] = ["listed", "unlisted", "deep_coverage", "record_close", "big_rise", "big_fall",
  "drawdown_50", "drawdown_75", "exchange_added", "exchange_removed", "halving"];

// The universe's reasons for not listing a coin that have a sentence (crypto_universe).
const REASONS = ["short_history", "inactive", "thin"];

type Translate = (key: never, values?: never) => string;

export function eventName(e: CoinEvent): string {
  return assetByPair(e.pair)?.name ?? e.pair.toUpperCase();
}

export function eventText(t: Translate, e: CoinEvent): string {
  const name = eventName(e);
  const value = e.kind === "record_close" || e.kind === "first_close" ? price(e.value)
    : e.kind === "halving" ? String(e.value ?? "") : percent(e.value == null ? null : Math.abs(e.value) * 100, 1);
  const known = e.kind === "unlisted" && e.detail != null && REASONS.includes(e.detail);
  const reason = known ? t(`markets.reason_${e.detail}` as never) : "";
  const kind = e.kind === "exchange_removed" && e.detail === "trading_off" ? "exchange_off"
    : e.kind === "unlisted" && !known ? "unlistedPlain" : e.kind;
  return t(`events.kinds.${kind}` as never, { name, value, reason } as never);
}
