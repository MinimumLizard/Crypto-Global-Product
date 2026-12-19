import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { CHARTS, isLive } from "@/lib/chart-catalogue";
import { CRYPTO_ASSETS, type CryptoAsset, assetByPair, coinName } from "@/lib/crypto-display";
import { cryptoUniverse } from "@/lib/data/crypto";
import { LESSONS } from "@/lib/lessons";
import { getViewer } from "@/lib/viewer";

// Every coin priced today, from the free coin universe (one row per coin), and ETH/BTC; the core coins if it cannot be
// read. A search must never break the page it sits on.
async function searchCoins(): Promise<CryptoAsset[]> {
  try {
    const universe = await cryptoUniverse(await getViewer());
    const pairs = universe.access.allowed ? Object.keys(universe.data?.pairs ?? {}) : [];
    const coins = pairs.map((p) => assetByPair(p)).filter((a): a is CryptoAsset => !!a && a.kind !== "fiat");
    if (coins.length) return [...coins.sort((a, b) => a.name.localeCompare(b.name)), ...CRYPTO_ASSETS.filter((a) => a.quote === "BTC")];
  } catch {
    // fall through to the core coins
  }
  return CRYPTO_ASSETS;
}

// One search box for coins, charts and lessons. Every result is rendered here as an ordinary link (hidden); the
// box itself and the filtering appear once public/terminal.js runs.
export default async function SiteSearch() {
  const [t, coins] = await Promise.all([getTranslations(), searchCoins()]);
  const items = [
    ...coins.map((a) => ({ href: `/crypto/${a.slug}`, title: coinName(a, t), extra: `${a.label} ${t(`crypto.sectors.${a.sector}.name` as never)}`, kind: t("search.coin") })),
    ...CHARTS.filter(isLive).map((c) => ({ href: `/charts/${c.slug}`, title: t(`charts.items.${c.slug}.title` as never), extra: "", kind: t("search.chart") })),
    ...LESSONS.map((l) => ({ href: `/learn/basics/${l.slug}`, title: t(`basics.lessons.${l.slug}.title` as never), extra: "", kind: t("search.lesson") })),
    ...([["/start", "nav.start"], ["/portfolio", "nav.portfolio"], ["/plans", "nav.plans"], ["/methods", "nav.methods"]] as const)
      .map(([href, key]) => ({ href, title: t(key), extra: "", kind: t("search.page") })),
  ];
  return (
    <div className="site-search" data-needs-js="" hidden>
      <input type="search" data-search-input="site-search-results" placeholder={t("search.placeholder")} aria-label={t("search.label")} />
      <ul id="site-search-results" className="search-results" hidden>
        {items.map((i) => (
          <li key={i.href} hidden data-text={`${i.title} ${i.extra}`.toLowerCase()}>
            <Link href={i.href}>{i.title}<span>{i.kind}</span></Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
