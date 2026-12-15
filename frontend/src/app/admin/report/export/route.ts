import type { NextRequest } from "next/server";
import { csv, download, readDays } from "@/lib/report";
import { needs } from "@/lib/session";
import { load } from "@/services/payment-api";
import type { PlatformDay } from "@/types/payment";

export async function GET(request: NextRequest) {
  await needs("see");
  const days = readDays(request.nextUrl.searchParams.get("days"));
  const rows = await load<PlatformDay[]>(`/v1/admin/report?days=${days}`);
  return download(
    csv(
      rows.map((r) => ({
        day: r.day,
        payments: r.payments,
        paid_paisa: r.volume,
        transfers: r.transfers,
        sent_paisa: r.transferred,
        refunds_paisa: r.refunds,
        added_paisa: r.added,
      })),
    ),
    `platform-${days}-days.csv`,
  );
}
