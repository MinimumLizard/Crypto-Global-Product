import Link from "next/link";
import { getTranslations } from "next-intl/server";

import AsOf from "@/components/AsOf";
import Chart from "@/components/Chart";
import CryptoNotice from "@/components/CryptoNotice";
import Locked from "@/components/Locked";
import CoinTable from "@/components/CoinTable";
import { EventList, RegulatorList } from "@/components/EventList";
import ModelFooter from "@/components/ModelFooter";
import Movers from "@/components/Movers";
import PreviewNote from "@/components/PreviewNote";
import Sparkline from "@/components/Sparkline";
import Term from "@/components/Term";
import { lineOption, weeklyPoints } from "@/lib/charts";
import { SECTORS, bigDollars, coinName, dollars, price } from "@/lib/crypto-display";
import { cryptoCycle, cryptoEvents, cryptoHistory, cryptoMarketCaps, cryptoOverview, cryptoPairCaps, cryptoUniverse, regulatorNews } from "@/lib/data/crypto";
import { NONE, date, pct, percent, tone } from "@/lib/format";
import { board, breadth, fromPeg, sectors } from "@/lib/markets";
import { FEED_KINDS } from "@/lib/events";
import { addDays } from "@/lib/time";
import { getViewer } from "@/lib/viewer";

export const dynamic = "force-dynamic";

export async function generateMetadata() {
  const t = await getTranslations();
  return { title: t("crypto.title") };
}

export default async function CryptoPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const [t, viewer, query] = await Promise.all([getTranslations(), getViewer(), searchParams]);
  const [overview, universe, caps, whole, btc, cycle] = await Promise.all([
    cryptoOverview(viewer),
    cryptoUniverse(viewer),
    cryptoPairCaps(viewer),
    cryptoMarketCaps(viewer, { limit: 0 }),
    cryptoHistory(viewer, "btcusd"),
    cryptoCycle(viewer, "btcusd"),
  ]);
  const latestDay = overview.data?.day ?? null;
  const [events, releases] = await Promise.all([
    cryptoEvents(viewer, { since: latestDay ? addDays(latestDay, -14) : undefined, kinds: FEED_KINDS, limit: 25 }),
    regulatorNews(viewer, { limit: 5 }),
  ]);
  // The universe is free like the prices; if it has not been computed yet, the board falls back to the core order.
  const markets = board(overview.data?.latest ?? [], universe.access.allowed ? universe.data?.pairs ?? null : null);
  const asked = typeof query.sector === "string" && SECTORS.includes(query.sector) ? query.sector : null;
  const tableRows = asked ? markets.listed.filter((r) => r.asset.sector === asked) : markets.listed;
  const groups = sectors(markets.listed);
  const wide = breadth(markets.listed);
  const sectorName = (s: string) => t(`crypto.sectors.${s}.name` as never);
  const cycleDays = cycle.data?.daily ?? [];
  const lastCycle = cycleDays[cycleDays.length - 1];

  return (
    <>
      <h1>{t("crypto.title")}</h1>
      <p className="lead">{t("crypto.intro")}</p>
      <CryptoNotice />
      {!overview.access.allowed ? (
        <Locked access={overview.access} />
      ) : (
        <>
          <AsOf day={overview.data?.day ?? null} calendar="crypto" />
          {markets.listed.length > 0 && (
            <p className="small">{t("markets.breadth", { up: wide.up, down: wide.down, total: markets.listed.length })}</p>
          )}
          <Movers rows={markets.listed} />

          {markets.ranked && groups.length > 1 && (
            <section>
              <h2>{t("markets.sectorsTitle")}</h2>
              <p className="section-sub">{t("markets.sectorsIntro")}</p>
              <p className="small"><Link href="/charts/sector-indices">{t("markets.sectorIndexLink")}</Link> · <Link href="/charts/market-breadth">{t("markets.breadthLink")}</Link></p>
              <div className="tiles sectors">
                {groups.map((g) => (
                  <Link key={g.sector} href={`/crypto?sector=${g.sector}#markets`} className={`tile stat sector-tile${asked === g.sector ? " current" : ""}`}>
                    <span className="label">{sectorName(g.sector)} · {t("markets.sectorCoins", { n: g.count })}</span>
                    <span className={`value ${tone(g.median7d)}`}>{pct(g.median7d, 1)}</span>
                    <span className="sub">
                      {t("markets.sectorMedian")}: {t("crypto.d1")} <span className={tone(g.median1d)}>{pct(g.median1d, 1)}</span>
                      {" · "}{t("crypto.d30")} <span className={tone(g.median30d)}>{pct(g.median30d, 1)}</span>
                    </span>
                    <span className="sub">{t("markets.sectorUp", { up: g.up1d, n: g.count })} · {t("markets.sectorLargest", { name: g.largest.asset.name })}</span>
                  </Link>
                ))}
              </div>
              <p className="small muted">{t("markets.sectorBig")}</p>
            </section>
          )}

          <div className="section-head" id="markets">
            <h2>{asked ? sectorName(asked) : t("markets.tableTitle")}</h2>
            <span className="small muted">{t("markets.tableCount", { n: tableRows.length })}</span>
          </div>
          {asked && (
            <p className="small">
              {t(`crypto.sectors.${asked}.about` as never)}{" "}
              {t("markets.showing", { sector: sectorName(asked), n: tableRows.length })}{" "}
              <Link href="/crypto#markets">{t("markets.showAll")}</Link>
            </p>
          )}
          {!markets.ranked && <p className="small muted">{t("markets.unranked")}</p>}
          {/* Coins priced in US dollars share one table, so every column compares like with like; pairs priced in
              bitcoin (ETH/BTC) are linked below it. */}
          <CoinTable id="markets-table" rows={tableRows} recent={overview.data?.recent ?? {}} ranked={markets.ranked} sectorChoice={!asked}
                     caps={caps.access.allowed ? caps.data ?? {} : {}} />

          {markets.thin.length > 0 && !asked && (
            <details className="card thin-coins" style={{ marginTop: 24 }}>
              <summary><strong>{t("markets.thinTitle", { n: markets.thin.length })}</strong></summary>
              <p className="small">{t("markets.thinIntro")}</p>
              <div className="table-wrap">
                <table className="markets">
                  <thead>
                    <tr><th>{t("markets.coin")}</th><th className="num">{t("markets.price")}</th><th className="num">{t("crypto.d7")}</th>
                      <th className="num"><Term id="dollarVolume">{t("markets.traded")}</Term></th><th>{t("markets.reason")}</th></tr>
                  </thead>
                  <tbody>
                    {markets.thin.map((r) => (
                      <tr key={r.pair}>
                        <td><Link href={`/crypto/${r.asset.slug}`}>{r.asset.name}</Link> <span className="sub">{r.asset.label}</span></td>
                        <td className="num">{price(r.close)}</td>
                        <td className={`num ${tone(r.ret_7d)}`}>{pct(r.ret_7d)}</td>
                        <td className="num">{dollars(r.universe?.med_dollar_volume_30d)}</td>
                        <td className="small">{r.universe?.reason ? t(`markets.reason_${r.universe.reason}` as never) : NONE}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          )}

          {markets.pegged.length > 0 && !asked && (
            <section style={{ marginTop: 24 }}>
              <h2>{t("markets.peggedTitle")}</h2>
              <p className="section-sub">{t("markets.peggedIntro")}</p>
              <div className="table-wrap">
                <table className="markets">
                  <thead>
                    <tr><th>{t("markets.coin")}</th><th className="num">{t("markets.price")}</th><th className="num">{t("markets.fromPeg")}</th>
                      <th className="num"><Term id="dollarVolume">{t("markets.traded")}</Term></th></tr>
                  </thead>
                  <tbody>
                    {markets.pegged.map((r) => (
                      <tr key={r.pair}>
                        <td><Link href={`/crypto/${r.asset.slug}`}>{r.asset.name}</Link> <span className="sub">{r.asset.label}</span></td>
                        <td className="num">{price(r.close)}</td>
                        <td className="num">{pct(fromPeg(r), 2)}</td>
                        <td className="num">{dollars(r.universe?.med_dollar_volume_30d)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          <p className="small" style={{ marginTop: 12 }}>
            {t("markets.inBitcoin")}{" "}
            {markets.crosses.map((r) => (
              <Link key={r.pair} href={`/crypto/${r.asset.slug}`}>{coinName(r.asset, t)} ({r.asset.label}) →</Link>
            ))}
          </p>
          {markets.ranked && (
            <p className="small muted">{t("markets.coverage", { listed: markets.listed.length, thin: markets.thin.length, pegged: markets.pegged.length })}</p>
          )}
          <p className="small">
            {whole.access.allowed && whole.data?.totals ? t("wholeMarket.line", {
              cap: bigDollars(whole.data.totals.total_market_cap), n: whole.data.totals.coins,
              btc: percent(whole.data.totals.btc_share == null ? null : whole.data.totals.btc_share * 100, 1),
            }) + " " : null}
            <Link href="/crypto/whole-market">{t("wholeMarket.link")} →</Link>
          </p>
          <p className="small muted" style={{ marginTop: 12 }}>{t("crypto.utcDay")} {t("crypto.history")}</p>
        </>
      )}

      <div className="section-head">
        <h2>{t("crypto.btcTitle")}</h2>
        <span className="tier-pill plus">{t("tiers.plus")}</span>
      </div>
      {!cycle.access.allowed ? (
        <Locked access={cycle.access} />
      ) : (
        <>
          <PreviewNote access={cycle.access} />
          {lastCycle && (
            <div className="tiles">
              <div className="tile stat">
                <span className="label"><Term id="movingAverage">{t("crypto.sma200wTile")}</Term></span>
                <span className="value">{price(lastCycle.sma_200w)}</span>
                <span className="sub">
                  {date(lastCycle.day)} · {t("crypto.sma200wChange", { pct: pct(lastCycle.sma_200w_chg_4w) })}
                </span>
              </div>
              <div className="tile stat">
                <span className="label">{t("crypto.priceVs200w")}</span>
                <span className="value">{lastCycle.sma_200w ? pct(lastCycle.close / lastCycle.sma_200w - 1) : NONE}</span>
                <span className="sub">{date(lastCycle.day)} · {price(lastCycle.close)}</span>
              </div>
            </div>
          )}
        </>
      )}
      {btc.access.allowed && btc.data && btc.data.length > 1 && (
        <>
        <Chart
          label={t("crypto.btcChart")}
          option={lineOption([
            { name: t("crypto.price"), points: weeklyPoints(btc.data, (r) => r.close) },
            ...(cycleDays.length ? [{ name: t("crypto.sma200w"), points: weeklyPoints(cycleDays, (r) => r.sma_200w), dashed: true }] : []),
          ], "USD", { logY: true })}
        />
        <p className="small muted">{t("crypto.btcChart")}</p>
        </>
      )}

      {events.access.allowed && (
        <section style={{ marginTop: 40 }}>
          <div className="section-head"><h2>{t("events.latestTitle")}</h2></div>
          <p className="section-sub">{t("events.latestIntro")}</p>
          <EventList events={events.data ?? []} />
          {releases.access.allowed && (
            <>
              <h3>{t("events.regulatorsTitle")}</h3>
              <p className="small muted">{t("events.regulatorsIntro")}</p>
              <RegulatorList news={releases.data ?? []} />
            </>
          )}
        </section>
      )}

      <ModelFooter models={["crypto_market", "crypto_universe", "crypto_marketcap", "crypto_cycle", "crypto_events"]} shownAbove={["crypto_risk"]} />
    </>
  );
}
