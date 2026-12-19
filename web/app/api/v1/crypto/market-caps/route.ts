import { badRequest, dateParam, respond } from "@/lib/api";
import { cryptoMarketCaps } from "@/lib/data/crypto";
import { getViewer } from "@/lib/viewer";

export const dynamic = "force-dynamic";

// The whole market on the latest snapshot day (or the latest on or before ?date=): totals, sectors by size and the
// 1,000 largest coins (decision 0028). Data provided by CoinMarketCap.com.
export async function GET(request: Request) {
  const date = dateParam(new URL(request.url));
  if (date === null) return badRequest("date must be YYYY-MM-DD");
  const result = await cryptoMarketCaps(await getViewer(), { date });
  return respond("crypto_marketcap", { access: result.access, data: result.data ? { day: result.data.day, totals: result.data.totals, sectors: result.data.sectors, coins: result.data.coins } : null });
}
