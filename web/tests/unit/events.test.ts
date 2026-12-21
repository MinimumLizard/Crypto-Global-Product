import { describe, expect, it } from "vitest";

import messages from "@/messages/en.json";
import type { CoinEvent } from "@/lib/data/crypto";
import { FEED_KINDS, eventText } from "@/lib/events";

// A tiny stand-in for next-intl's translator: looks the key up and fills {placeholders}.
function t(key: string, values: Record<string, string> = {}): string {
  const text = key.split(".").reduce<unknown>((o, k) => (o as Record<string, unknown>)?.[k], messages);
  if (typeof text !== "string") throw new Error(`missing message ${key}`);
  return text.replace(/\{(\w+)\}/g, (_, k: string) => values[k] ?? "");
}
const tr = t as never;
const ev = (kind: CoinEvent["kind"], value: number | null = null, detail: string | null = null): CoinEvent =>
  ({ pair: "solusd", day: "2026-12-18", kind, value, detail });

describe("coin events read as plain sentences", () => {
  it("gives moves and falls without a sign, and highs as prices", () => {
    expect(eventText(tr, ev("big_fall", -0.123))).toBe("fell 12.3% in a day, an unusually large move for this coin.");
    expect(eventText(tr, ev("big_rise", 0.091))).toContain("rose 9.1% in a day");
    expect(eventText(tr, ev("drawdown_75", -0.8))).toContain("closed 80.0% below its highest close");
    expect(eventText(tr, ev("record_close", 168.5))).toContain("$168.50");
  });

  it("says why a coin left the list when the reason has a sentence, and plainly otherwise", () => {
    expect(eventText(tr, ev("unlisted", null, "thin"))).toContain("Why: A typical day sees under $10,000");
    expect(eventText(tr, ev("unlisted", null, "something_new"))).toBe("is no longer listed beside the other coins.");
    expect(eventText(tr, ev("exchange_removed", null, "trading_off"))).toBe("Bitstamp switched off trading in it.");
  });

  it("has a sentence for every kind the feeds show", () => {
    for (const k of FEED_KINDS) expect(() => eventText(tr, ev(k, 1, null))).not.toThrow();
  });
});
