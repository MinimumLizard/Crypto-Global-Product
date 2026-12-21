import { badRequest, respond } from "@/lib/api";
import { macroLines } from "@/lib/data/charts";
import { getViewer } from "@/lib/viewer";

export const dynamic = "force-dynamic";

// US macro series from the agencies (model us_macro, decision 0029): ?series=net_liquidity,ust_10y (default: the
// main ones). Balances in US dollars, yields and spreads in percent, inflation as the change over 12 months in percent.
const DEFAULT = ["net_liquidity", "fed_total_assets", "tga_wednesday", "fed_reverse_repos", "ust_3m", "ust_2y", "ust_10y",
  "ust_30y", "spread_10y_2y", "spread_10y_3m", "cpi_yoy", "core_cpi_yoy", "unemployment"];

export async function GET(request: Request) {
  const asked = new URL(request.url).searchParams.get("series");
  const series = asked ? asked.split(",") : DEFAULT;
  if (series.length > 30 || !series.every((s) => /^[a-z0-9_]{1,40}$/.test(s))) return badRequest("series: up to 30 names, comma-separated");
  return respond("us_macro", await macroLines(await getViewer(), series));
}
