import Link from "next/link";
import { getTranslations } from "next-intl/server";

import Sparkline from "./Sparkline";
import Term from "./Term";
import { dollars, price } from "@/lib/crypto-display";
import { pct, percent, tone } from "@/lib/format";
import type { MarketCapCoin } from "@/lib/data/crypto";
import type { MarketRow } from "@/lib/markets";

// The markets table, in the manner of a research terminal: every listed coin's latest close and its changes, its
// sector and how much it trades, sortable by any column, searchable and filterable by sector, with a star to add a
// coin to the visitor's watchlist. All of it is rendered here; public/terminal.js only sorts, filters and stars (the
// search box, the sector filter, the stars and the watchlist switch appear once it runs). The "#" column is the coin's
// rank by how much it trades on our price source, not a judgement of it.
export default async function CoinTable({ id, rows, recent, ranked = true, sectorChoice = true, caps = {} }: {
  id: string; rows: MarketRow[]; recent: Record<string, number[]>; ranked?: boolean; sectorChoice?: boolean;
  caps?: Record<string, MarketCapCoin>; // market capitalisation by pair, once CoinMarketCap's snapshot is switched on
}) {
  const t = await getTranslations();
  const num = (v: number | null | undefined) => (typeof v === "number" && Number.isFinite(v) ? String(v) : "");
  const cols = [
    ["price", t("markets.price")], ["d1", t("crypto.d1")], ["d7", t("crypto.d7")], ["d30", t("crypto.d30")],
    ["y1", t("crypto.y1")], ["dd", t("markets.fromHigh")], ["vol", t("markets.vol30")], ["traded", t("markets.traded")],
  ] as const;
  const withCaps = rows.some((r) => caps[r.pair]?.market_cap != null);
  const present = [...new Set(rows.map((r) => r.asset.sector))];
  return (
    <>
      <div className="table-tools" data-needs-js hidden>
        <input type="search" data-filter={id} placeholder={t("markets.search")} aria-label={t("markets.search")} />
        {sectorChoice && present.length > 1 && (
          <select data-sector-filter={id} aria-label={t("markets.sectorFilter")} defaultValue="">
            <option value="">{t("markets.allSectors")}</option>
            {present.map((s) => <option key={s} value={s}>{t(`crypto.sectors.${s}.name` as never)}</option>)}
          </select>
        )}
        <label><input type="checkbox" data-watch-only={id} /> {t("markets.watchOnly")}</label>
      </div>
      <div className="table-wrap">
        <table id={id} className="markets terminal" data-coins="">
          <thead>
            <tr>
              <th className="star-col"><span className="visually-hidden">{t("markets.watch")}</span></th>
              <th className="num" data-col="1" tabIndex={0}>{ranked ? <Term id="liquidityRank">#</Term> : "#"}</th>
              <th>{t("markets.coin")}</th>
              {cols.map(([k, label], i) => (
                <th key={k} className={`num${k === "y1" || k === "dd" || k === "vol" || k === "traded" ? " hide-sm" : ""}`} data-col={i + 3} tabIndex={0}>
                  {k === "dd" ? <Term id="drawdown">{label}</Term> : k === "vol" ? <Term id="volatility">{label}</Term>
                    : k === "traded" ? <Term id="dollarVolume">{label}</Term> : label}
                </th>
              ))}
              {withCaps && <th className="num hide-sm" data-col={cols.length + 3} tabIndex={0}><Term id="marketCap">{t("markets.marketCap")}</Term></th>}
              <th className="spark-col">{t("markets.last90")}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => {
              const { asset } = r;
              const sector = t(`crypto.sectors.${asset.sector}.name` as never);
              const rank = r.universe?.liquidity_rank ?? i + 1;
              return (
                <tr key={r.pair} data-slug={asset.slug} data-sector={asset.sector}
                    data-search={`${asset.name} ${asset.label} ${sector}`.toLowerCase()}>
                  <td className="star-col">
                    <button type="button" className="star" suppressHydrationWarning data-star={asset.slug} aria-pressed="false" hidden data-needs-js=""
                            data-label-on={t("markets.unwatch")} data-label-off={t("markets.watch")} aria-label={`${t("markets.watch")}: ${asset.name}`}>☆</button>
                  </td>
                  <td className="num muted" data-v={rank}>{rank}</td>
                  <td>
                    <Link className="sym" href={`/crypto/${asset.slug}`}>{asset.name}</Link>
                    <span className="sub">{asset.label} · <Link className="sector-link" href={`/crypto?sector=${asset.sector}`}>{sector}</Link></span>
                  </td>
                  <td className="num" data-v={num(r.close)}>{price(r.close, asset.quote)}</td>
                  <td className={`num ${tone(r.ret_1d)}`} data-v={num(r.ret_1d)}>{pct(r.ret_1d)}</td>
                  <td className={`num ${tone(r.ret_7d)}`} data-v={num(r.ret_7d)}>{pct(r.ret_7d)}</td>
                  <td className={`num ${tone(r.ret_30d)}`} data-v={num(r.ret_30d)}>{pct(r.ret_30d)}</td>
                  <td className={`num hide-sm ${tone(r.ret_1y)}`} data-v={num(r.ret_1y)}>{pct(r.ret_1y)}</td>
                  <td className="num hide-sm" data-v={num(r.drawdown)}>{pct(r.drawdown, 1)}</td>
                  <td className="num hide-sm" data-v={num(r.vol_30d)}>{percent(r.vol_30d == null ? null : r.vol_30d * 100, 0)}</td>
                  <td className="num hide-sm" data-v={num(r.universe?.med_dollar_volume_30d)}>{dollars(r.universe?.med_dollar_volume_30d)}</td>
                  {withCaps && <td className="num hide-sm" data-v={num(caps[r.pair]?.market_cap)}>{dollars(caps[r.pair]?.market_cap)}</td>}
                  <td className="spark-col"><Sparkline values={recent[r.pair] ?? []} label={`${asset.name}, ${t("markets.last90")}`} /></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
