import { respond } from "@/lib/api";
import { correlationTable, cryptoBreadth, sectorIndices } from "@/lib/data/crypto";
import { getViewer } from "@/lib/viewer";

export const dynamic = "force-dynamic";

// How widely the listed coins move together (model crypto_breadth, decision 0029): breadth every day, each sector's
// equal-weighted index, and the latest Sunday's correlation table. A free visitor gets the same a week late.
export async function GET() {
  const viewer = await getViewer();
  const [breadth, sectors, table] = await Promise.all([cryptoBreadth(viewer), sectorIndices(viewer), correlationTable(viewer)]);
  return respond("crypto_breadth", {
    access: breadth.access,
    data: breadth.data ? { breadth: breadth.data, sectors: sectors.data ?? [], correlation: table.data ?? { day: null, cells: [] } } : null,
  });
}
