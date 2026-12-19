import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { assetByPair } from "@/lib/crypto-display";
import type { CoinEvent, RegulatorNews } from "@/lib/data/crypto";
import { eventText } from "@/lib/events";
import { date } from "@/lib/format";

// A dated list of coin events (model crypto_events), each told as one plain sentence, and US regulators' releases
// with a link to the regulator's own page. Events describe what happened; none says what to do.
export async function EventList({ events, showCoin = true }: { events: CoinEvent[]; showCoin?: boolean }) {
  const t = await getTranslations();
  if (!events.length) return <p className="muted small">{t("events.none")}</p>;
  return (
    <ul className="event-list">
      {events.map((e) => {
        const asset = assetByPair(e.pair);
        return (
          <li key={`${e.pair}-${e.day}-${e.kind}`}>
            <span className="when">{date(e.day)}</span>
            <span className="what">
              {showCoin && asset ? <><Link href={`/crypto/${asset.slug}`}>{asset.name}</Link>{": "}</> : null}
              {eventText(t as never, e)}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

export async function RegulatorList({ news }: { news: RegulatorNews[] }) {
  const t = await getTranslations();
  if (!news.length) return <p className="muted small">{t("events.noReleases")}</p>;
  return (
    <>
      <ul className="event-list">
        {news.map((n) => (
          <li key={`${n.agency}-${n.guid}`}>
            <span className="when">{date(n.day)}</span>
            <span className="what">
              <a href={n.link} rel="noopener noreferrer" target="_blank">{n.title}</a>
              <span className="sub"> · {t(`events.agency.${n.agency}` as never)}</span>
            </span>
          </li>
        ))}
      </ul>
      <p className="small muted">{t("events.releasesSource")}</p>
    </>
  );
}
