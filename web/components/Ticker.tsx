import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { price } from "@/lib/crypto-display";
import { cryptoOverview, cryptoUniverse } from "@/lib/data/crypto";
import type { Viewer } from "@/lib/entitlements";
import { date, pct, tone } from "@/lib/format";
import { board } from "@/lib/markets";

const SHOWN = 15; // the most traded listed coins

// The strip under the header: each tracked asset's latest close and its change on the day, from the free
// crypto_market model (read through the tier check like everything else). If the data cannot be read, the strip is
// left out rather than breaking the page.
export default async function Ticker({ viewer }: { viewer: Viewer }) {
  const t = await getTranslations();
  let overview: Awaited<ReturnType<typeof cryptoOverview>>;
  let universe: Awaited<ReturnType<typeof cryptoUniverse>> | null = null;
  try {
    [overview, universe] = await Promise.all([cryptoOverview(viewer), cryptoUniverse(viewer).catch(() => null)]);
  } catch {
    return null;
  }
  if (!overview.access.allowed || !overview.data?.day) return null;
  const rows = board(overview.data.latest, universe?.access.allowed ? universe.data?.pairs ?? null : null).listed.slice(0, SHOWN);
  return (
    <div className="ticker" aria-label={t("ticker.label")}>
      <ul>
        <li className="asof-cell">
          {t("ticker.close", { date: date(overview.data.day) })}
        </li>
        {rows.map((r) => {
          const { asset } = r;
          return (
            <li key={r.pair}>
              <Link href={`/crypto/${asset.slug}`}>
                <span className="sym">{asset.quote === "USD" ? asset.label.replace("/USD", "") : asset.label}</span>
                <span className="px">
                  {price(r.close, asset.quote)}
                  <span className={tone(r.ret_1d)}>{pct(r.ret_1d)}</span>
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
