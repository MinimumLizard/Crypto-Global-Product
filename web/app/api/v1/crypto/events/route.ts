import { badRequest, respond } from "@/lib/api";
import { assetBySlug } from "@/lib/crypto-display";
import { cryptoEvents, regulatorNews } from "@/lib/data/crypto";
import { getViewer } from "@/lib/viewer";

export const dynamic = "force-dynamic";

// Coin events from our own data, newest first (?asset=<slug> for one coin), with US regulators' releases that name
// crypto-assets (or that coin). Model crypto_events (decision 0029).
export async function GET(request: Request) {
  const slug = new URL(request.url).searchParams.get("asset");
  const asset = slug ? assetBySlug(slug) : undefined;
  if (slug && (!asset || asset.quote !== "USD")) return badRequest("asset must be a dollar coin's slug");
  const viewer = await getViewer();
  const [events, releases] = await Promise.all([
    cryptoEvents(viewer, { pair: asset?.pair, limit: 100 }),
    regulatorNews(viewer, { pair: asset?.pair, limit: 20 }),
  ]);
  return respond("crypto_events", { access: events.access, data: events.data ? { events: events.data, releases: releases.data ?? [] } : null });
}
