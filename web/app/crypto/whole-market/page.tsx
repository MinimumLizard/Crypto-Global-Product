import Link from "next/link";
import { getTranslations } from "next-intl/server";

import AsOf from "@/components/AsOf";
import Chart from "@/components/Chart";
import CryptoNotice from "@/components/CryptoNotice";
import Locked from "@/components/Locked";
import ModelFooter from "@/components/ModelFooter";
import Term from "@/components/Term";
import { lineOption } from "@/lib/charts";
import { assetByPair, bigDollars, compact, dollars, price } from "@/lib/crypto-display";
import { cryptoMarketCaps } from "@/lib/data/crypto";
import { pct, percent, tone } from "@/lib/format";
import { getViewer } from "@/lib/viewer";

export const dynamic = "force-dynamic";

export async function generateMetadata() {
  const t = await getTranslations();
  return { title: t("wholeMarket.title") };
}

const SHOW = { top: 100, more: 250, all: 1000 } as const;

// The whole crypto market by size, from CoinMarketCap's daily snapshot of the 1,000 largest coins (model
// crypto_marketcap, free): totals and shares, sectors by size, and every coin with its market capitalisation. Coins
// that also trade on Bitstamp link to their page with its long history. Until the snapshot is switched on, the page
// says so and links to the coins we do cover.
export default async function WholeMarketPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const [t, viewer, query] = await Promise.all([getTranslations(), getViewer(), searchParams]);
  const show = query.show === "all" ? SHOW.all : query.show === "more" ? SHOW.more : SHOW.top;
  const caps = await cryptoMarketCaps(viewer, { limit: show });
  const data = caps.data;
  const totals = data?.totals;
  const share = (v: number | null | undefined) => percent(v == null ? null : v * 100, 1);
  const sector = (s: string) => t(`crypto.sectors.${s}.name` as never);

  return (
    <>
      <p className="small"><Link href="/crypto">← {t("crypto.title")}</Link></p>
      <h1>{t("wholeMarket.title")}</h1>
      <p className="lead">{t("wholeMarket.intro")}</p>
      <CryptoNotice />
      {!caps.access.allowed ? <Locked access={caps.access} /> : !totals ? (
        <p className="notice">{t("wholeMarket.notYet")} <Link href="/crypto">{t("wholeMarket.seeCovered")} →</Link></p>
      ) : (
        <>
          <AsOf day={data!.day} calendar="crypto" />
          <div className="tiles">
            <div className="tile stat"><span className="label"><Term id="marketCap">{t("wholeMarket.total")}</Term></span>
              <span className="value">{bigDollars(totals.total_market_cap)}</span>
              <span className="sub">{t("wholeMarket.coins", { n: totals.coins })}</span></div>
            <div className="tile stat"><span className="label">{t("wholeMarket.btcShare")}</span>
              <span className="value">{share(totals.btc_share)}</span><span className="sub">{t("wholeMarket.ethShare", { pct: share(totals.eth_share) })}</span></div>
            <div className="tile stat"><span className="label">{t("wholeMarket.stableShare")}</span>
              <span className="value">{share(totals.stablecoin_share)}</span><span className="sub">{t("wholeMarket.top10", { pct: share(totals.top10_share) })}</span></div>
            <div className="tile stat"><span className="label">{t("wholeMarket.volume")}</span>
              <span className="value">{bigDollars(totals.total_volume_24h)}</span><span className="sub">{t("wholeMarket.volumeSub")}</span></div>
          </div>
          {data!.history.length > 1 && (
            <Chart label={t("wholeMarket.historyChart")} option={lineOption([
              { name: t("wholeMarket.total"), points: data!.history.map((h) => [h.day, h.total_market_cap] as [string, number]) },
            ], "USD")} />
          )}

          <h2>{t("wholeMarket.sectorsTitle")}</h2>
          <p className="section-sub">{t("wholeMarket.sectorsIntro")}</p>
          <div className="table-wrap">
            <table className="markets">
              <thead><tr><th>{t("coin.sector")}</th><th className="num">{t("wholeMarket.coinsCol")}</th><th className="num">{t("wholeMarket.capCol")}</th>
                <th className="num">{t("wholeMarket.shareCol")}</th><th className="num">{t("wholeMarket.d1")}</th><th className="num hide-sm">{t("crypto.d7")}</th></tr></thead>
              <tbody>
                {data!.sectors.map((s) => (
                  <tr key={s.sector}>
                    <td>{sector(s.sector)}<span className="share-bar" style={{ width: `${Math.max(1, Math.round(s.share * 100))}%` }} aria-hidden="true" /></td>
                    <td className="num">{s.coins}</td>
                    <td className="num">{bigDollars(s.market_cap)}</td>
                    <td className="num">{share(s.share)}</td>
                    <td className={`num ${tone(s.ret_24h)}`}>{pct(s.ret_24h, 1)}</td>
                    <td className={`num hide-sm ${tone(s.ret_7d)}`}>{pct(s.ret_7d, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="section-head"><h2>{t("wholeMarket.coinsTitle")}</h2>
            <span className="small muted">{t("wholeMarket.showing", { n: data!.coins.length, total: totals.coins })}</span></div>
          <div className="table-tools" data-needs-js hidden>
            <input type="search" data-filter="whole-market" placeholder={t("markets.search")} aria-label={t("markets.search")} />
          </div>
          <div className="table-wrap">
            <table id="whole-market" className="markets terminal" data-coins="">
              <thead><tr>
                <th className="num" data-col="0" tabIndex={0}>#</th><th>{t("markets.coin")}</th>
                <th className="num" data-col="2" tabIndex={0}>{t("markets.price")}</th>
                <th className="num" data-col="3" tabIndex={0}>{t("wholeMarket.d1")}</th>
                <th className="num" data-col="4" tabIndex={0}>{t("crypto.d7")}</th>
                <th className="num" data-col="5" tabIndex={0}><Term id="marketCap">{t("wholeMarket.capCol")}</Term></th>
                <th className="num hide-sm" data-col="6" tabIndex={0}>{t("wholeMarket.shareCol")}</th>
                <th className="num hide-sm" data-col="7" tabIndex={0}>{t("wholeMarket.volCol")}</th>
                <th className="num hide-sm" data-col="8" tabIndex={0}>{t("wholeMarket.supplyCol")}</th>
              </tr></thead>
              <tbody>
                {data!.coins.map((c) => {
                  const a = c.pair ? assetByPair(c.pair) : undefined;
                  const v = (x: number | null) => (x == null ? "" : String(x));
                  return (
                    <tr key={c.cmc_id} data-search={`${c.name} ${c.symbol} ${sector(c.sector)}`.toLowerCase()}>
                      <td className="num muted" data-v={c.rank}>{c.rank}</td>
                      <td>{a ? <Link className="sym" href={`/crypto/${a.slug}`}>{c.name}</Link> : <span className="sym">{c.name}</span>}
                        <span className="sub">{c.symbol} · {sector(c.sector)}{a ? ` · ${t("wholeMarket.history")}` : ""}</span></td>
                      <td className="num" data-v={c.price}>{price(c.price)}</td>
                      <td className={`num ${tone(c.ret_24h)}`} data-v={v(c.ret_24h)}>{pct(c.ret_24h)}</td>
                      <td className={`num ${tone(c.ret_7d)}`} data-v={v(c.ret_7d)}>{pct(c.ret_7d)}</td>
                      <td className="num" data-v={v(c.market_cap)}>{dollars(c.market_cap)}</td>
                      <td className="num hide-sm" data-v={v(c.share)}>{percent(c.share == null ? null : c.share * 100, 2)}</td>
                      <td className="num hide-sm" data-v={v(c.volume_24h)}>{dollars(c.volume_24h)}</td>
                      <td className="num hide-sm" data-v={v(c.circulating_supply)}>{compact(c.circulating_supply)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="small">
            {show < SHOW.more && <Link href="/crypto/whole-market?show=more">{t("wholeMarket.showMore", { n: SHOW.more })}</Link>}{" "}
            {show < SHOW.all && <Link href="/crypto/whole-market?show=all">{t("wholeMarket.showAll", { n: totals.coins })}</Link>}
          </p>
          <p className="small muted">{t("wholeMarket.attribution")}</p>
        </>
      )}
      <ModelFooter models={["crypto_marketcap"]} shownAbove={["crypto_risk"]} />
    </>
  );
}
