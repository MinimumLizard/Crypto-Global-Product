import { badRequest, dateParam, respond } from "@/lib/api";
import { cryptoUniverse } from "@/lib/data/crypto";
import { getViewer } from "@/lib/viewer";

export const dynamic = "force-dynamic";

// Every dollar pair on the latest day (or the latest on or before ?date=): how much it trades, whether it is listed and
// why not, its rank by trading, and whether the chart library covers it (decision 0028).
export async function GET(request: Request) {
  const date = dateParam(new URL(request.url));
  if (date === null) return badRequest("date must be YYYY-MM-DD");
  const result = await cryptoUniverse(await getViewer(), date);
  return respond("crypto_universe", { access: result.access, data: result.data ? { day: result.data.day, pairs: Object.values(result.data.pairs) } : null });
}
