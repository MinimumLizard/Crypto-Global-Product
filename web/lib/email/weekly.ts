// Builds the weekly e-mail for one market and one tier. Every number is read through the site's data functions,
// which pass the single tier check (lib/entitlements.ts), so a free subscriber's e-mail cannot carry a paid number:
// hard rule 4 applies to e-mail exactly as to pages, and the tier-leak tests check the preview page (/email/crypto).
import "server-only";

import { getTranslations } from "next-intl/server";

import { SITE_WIDE_DISCLAIMERS } from "@/components/Disclaimer";
import { bigDollars, coinName, dollars, price } from "../crypto-display";
import { cryptoBreadth, cryptoCycle, cryptoEvents, cryptoMarketCaps, cryptoOverview, cryptoTrend, cryptoUniverse } from "../data/crypto";
import { FEED_KINDS, eventName, eventText } from "../events";
import { addDays } from "../time";
import { board } from "../markets";
import { chartLatest, macroLatest, networkLatest } from "../data/charts";
import type { Viewer } from "../entitlements";
import { date, int, num, pct, percent, ratio, tone } from "../format";
import { registry } from "../registry";
import type { Digest, Section } from "./digest";

export const MARKETS = ["crypto"] as const;
export type Market = (typeof MARKETS)[number];
export function isMarket(v: unknown): v is Market {
  return typeof v === "string" && (MARKETS as readonly string[]).includes(v);
}

export interface Links {
  site: string; // "" for links within the site (the preview); the full address in a sent e-mail
  unsubscribe: string; // filled in per subscriber by the sender: the only part that differs between two e-mails
}

const translator = () => getTranslations();
type T = Awaited<ReturnType<typeof translator>>;

async function cryptoSections(t: T, viewer: Viewer, links: Links): Promise<{ day: string | null; sections: Section[]; preheader: string }> {
  const [overview, universe, whole] = await Promise.all([cryptoOverview(viewer), cryptoUniverse(viewer), cryptoMarketCaps(viewer, { limit: 0 })]);
  const totals = whole.access.allowed ? whole.data?.totals : null;
  const wholeLine = totals ? ` ${t("wholeMarket.line", { cap: bigDollars(totals.total_market_cap), n: totals.coins,
    btc: percent(totals.btc_share == null ? null : totals.btc_share * 100, 1) })}` : "";
  const day = overview.data?.day ?? null;
  if (!day) return { day: null, sections: [], preheader: "" };
  // The ten most traded listed coins, then ETH/BTC (the whole list is on the site).
  const markets = board(overview.data?.latest ?? [], universe.access.allowed ? universe.data?.pairs ?? null : null);
  const rows = [...markets.listed.slice(0, 10), ...markets.crosses];
  const name = (pair: string) => { const r = rows.find((x) => x.pair === pair); return r ? coinName(r.asset, t) : pair; };
  const week = (pair: string) => rows.find((r) => r.pair === pair)?.ret_7d ?? null;
  const plans = `${links.site}/plans`;
  const sections: Section[] = [{
    title: t("email.crypto.numbers"),
    intro: t("email.crypto.intro") + wholeLine,
    table: {
      head: [t("email.crypto.asset"), t("email.crypto.close"), t("email.crypto.fromHigh"), t("email.crypto.traded"), t("email.crypto.week")],
      rows: rows.map((r) => ({ cells: [name(r.pair), price(r.close, r.asset.quote), pct(r.drawdown, 1), dollars(r.universe?.med_dollar_volume_30d), pct(r.ret_7d, 1)], tone: tone(r.ret_7d) })),
    },
    empty: t("email.noData"),
  }];
  // The week's events across the listed coins (free, our own data): the twelve newest.
  const events = await cryptoEvents(viewer, { since: addDays(day, -6), kinds: FEED_KINDS, limit: 12 });
  if (events.access.allowed && !events.access.maxDate) {
    sections.push({
      title: t("email.crypto.events"),
      intro: t("email.crypto.eventsIntro"),
      lines: (events.data ?? []).map((e) => ({ label: `${date(e.day)} · ${eventName(e)}`, value: eventText(t as never, e) })),
      empty: t("events.none"),
      link: { label: t("email.crypto.seeMarkets"), href: `${links.site}/crypto` },
    });
  }

  // Across the market (Charts): the latest breadth figures, never a week-old free preview in an e-mail.
  const breadthLatest = await cryptoBreadth(viewer, { latest: true });
  const bl = breadthLatest.access.allowed && !breadthLatest.access.maxDate ? breadthLatest.data?.[0] ?? null : null;
  const share = (v: number | null) => percent(v == null ? null : v * 100, 0);
  if (bl) {
    sections.push({
      title: t("email.crypto.breadth"), intro: t("email.crypto.breadthIntro"),
      lines: [
        { label: t("email.crypto.breadthCoins"), value: int(bl.coins) },
        { label: t("email.crypto.breadthAbove200"), value: share(bl.above_200d) },
        { label: t("email.crypto.breadthAhead"), value: share(bl.ahead_btc_90d) },
        { label: t("email.crypto.breadthCorr"), value: num(bl.avg_corr_btc_90d, 2) },
      ],
      link: { label: t("email.crypto.link"), href: `${links.site}/charts/market-breadth` },
    });
  } else {
    sections.push({ title: t("email.crypto.breadth"), locked: { text: t("email.crypto.breadthLocked"), cta: t("email.crypto.seePlans"), href: `${links.site}/plans`, model: "crypto_breadth" } });
  }

  // US macro (Charts): the latest figures, never a week-old free preview in an e-mail.
  const macro = await macroLatest(viewer, ["net_liquidity", "ust_10y", "spread_10y_2y", "cpi_yoy"]);
  const ml = macro.access.allowed && !macro.access.maxDate ? macro.data : null;
  if (ml && ml.net_liquidity) {
    sections.push({
      title: t("email.crypto.macro"), intro: t("email.crypto.macroIntro"),
      lines: [
        { label: t("charts.macro.net"), value: bigDollars(ml.net_liquidity.value), note: t("charts.macro.weekOf", { date: date(ml.net_liquidity.day) }) },
        { label: t("charts.macro.tenYear"), value: percent(ml.ust_10y?.value, 2) },
        { label: t("charts.macro.lines.spread_10y_2y"), value: num(ml.spread_10y_2y?.value, 2) },
        { label: t("charts.macro.cpi"), value: percent(ml.cpi_yoy?.value, 1) },
      ],
      link: { label: t("email.crypto.link"), href: `${links.site}/charts/net-liquidity` },
    });
  } else if (!ml) {
    sections.push({ title: t("email.crypto.macro"), locked: { text: t("email.crypto.macroLocked"), cta: t("email.crypto.seePlans"), href: `${links.site}/plans`, model: "us_macro" } });
  }

  // Plus and Pro: a subscriber below the tier gets the invitation, never the figures (and not a delayed free preview
  // either: an e-mail dated this week should not carry last week's numbers as if they were this week's).
  const [cycle, trend] = await Promise.all([cryptoCycle(viewer, "btcusd", { history: false }), cryptoTrend(viewer, "btcusd", { history: false })]);
  const c = cycle.access.allowed && !cycle.access.maxDate ? cycle.data?.daily[0] ?? null : null;
  if (c) {
    sections.push({
      title: t("email.crypto.cycle"), intro: t("email.crypto.cycleIntro"),
      lines: [
        { label: t("email.crypto.vs200w"), value: c.sma_200w ? pct(c.close / c.sma_200w - 1, 1) : "—",
          note: t("email.crypto.vs200wNote", { value: price(c.sma_200w) }) },
        { label: t("email.crypto.mayer"), value: ratio(c.mayer) },
        { label: t("email.crypto.halving"), value: int(c.days_since_halving) },
      ],
    });
  } else if (!cycle.access.allowed || cycle.access.maxDate) {
    sections.push({ title: t("email.crypto.cycle"), locked: { text: t("email.crypto.cycleLocked"), cta: t("email.crypto.seePlans"), href: plans, model: "crypto_cycle" } });
  }
  if (trend.access.allowed && !trend.access.maxDate && trend.data?.rows.length) {
    sections.push({
      title: t("email.crypto.trend"), intro: t("email.crypto.trendIntro"),
      lines: trend.data.rows.map((r) => ({ label: t(`email.crypto.fit_${r.fit}`), value: num(r.position, 2),
                                           note: t("email.crypto.fitted", { value: price(r.fitted) }) })),
    });
  } else if (!trend.access.allowed || trend.access.maxDate) {
    sections.push({ title: t("email.crypto.trend"), locked: { text: t("email.crypto.trendLocked"), cta: t("email.crypto.seePlans"), href: plans, model: "crypto_trend_bands" } });
  }
  const lib = await chartLatest(viewer, "btcusd");
  if (lib.access.allowed && !lib.access.maxDate && lib.data?.day) {
    const v = lib.data.values;
    const btcClose = rows.find((r) => r.pair === "btcusd")?.close ?? null;
    sections.push({
      title: t("email.crypto.library"), intro: t("email.crypto.libraryIntro"),
      lines: [
        { label: t("charts.lines.sma_350"), value: price(v.sma_350), note: v.sma_350 && btcClose ? t("email.crypto.libraryRatio", { value: ratio(btcClose / v.sma_350) }) : undefined },
        { label: t("charts.lines.rsi_14w"), value: num(v.rsi_14w, 1) },
        { label: t("charts.lines.sharpe_365d"), value: num(v.sharpe_365d, 2) },
      ],
    });
  } else if (!lib.access.allowed || lib.access.maxDate) {
    sections.push({ title: t("email.crypto.library"), locked: { text: t("email.crypto.libraryLocked"), cta: t("email.crypto.seePlans"), href: plans, model: "crypto_charts" } });
  }
  const network = await networkLatest(viewer);
  if (network.access.allowed && !network.access.maxDate && network.data?.day) {
    const v = network.data.values;
    sections.push({
      title: t("email.crypto.network"), intro: t("email.crypto.networkIntro"),
      lines: [
        { label: t("charts.lines.supply"), value: int(v.supply) },
        { label: t("charts.lines.blocks_to_halving"), value: int(v.blocks_to_halving) },
        { label: t("charts.lines.hash_rate_7d"), value: `${num(v.hash_rate_7d, 0)} EH/s` },
      ],
    });
  } else if (!network.access.allowed || network.access.maxDate) {
    sections.push({ title: t("email.crypto.network"), locked: { text: t("email.crypto.networkLocked"), cta: t("email.crypto.seePlans"), href: plans, model: "btc_network" } });
  }
  sections[sections.length - 1].link = { label: t("email.crypto.link"), href: `${links.site}/crypto` };
  return { day, sections, preheader: t("email.crypto.preheader", { btc: pct(week("btcusd"), 1), eth: pct(week("ethusd"), 1), date: date(day) }) };
}

/** The e-mail one tier's subscribers get for one market this week. */
export async function weeklyDigest(viewer: Viewer, market: Market, links: Links): Promise<Digest> {
  const t = await translator();
  const name = t(`email.markets.${market}`);
  const built = await cryptoSections(t, viewer, links);
  const when = built.day ? date(built.day) : null;
  return {
    subject: when ? t("email.subject", { market: name, date: when }) : t("email.subjectNoData", { market: name }),
    preheader: built.preheader || t("email.noData"),
    eyebrow: t("email.eyebrow", { tier: t(`tiers.${viewer.tier}`) }),
    heading: when ? t("email.heading", { market: name, date: when }) : t("email.headingNoData", { market: name }),
    sections: built.sections.length ? built.sections : [{ title: name, empty: t("email.noData") }],
    disclaimers: [...SITE_WIDE_DISCLAIMERS, "crypto_risk"].map((k) => registry.disclaimers[k]?.en).filter((x): x is string => !!x),
    footer: [t("email.footer", { market: name })],
    unsubscribe: { label: t("email.unsubscribe"), href: links.unsubscribe },
  };
}
