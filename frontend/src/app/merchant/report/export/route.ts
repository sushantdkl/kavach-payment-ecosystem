import type { NextRequest } from "next/server";
import { csv, download, readDays } from "@/lib/report";
import { load } from "@/services/payment-api";
import type { SalesDay } from "@/types/payment";

/** Amounts are in paisa, as in the ledger, so a spreadsheet cannot round them. */
export async function GET(request: NextRequest) {
  const days = readDays(request.nextUrl.searchParams.get("days"));
  const rows = await load<SalesDay[]>(`/v1/merchant/report?days=${days}`);
  return download(csv(rows.map((r) => ({ day: r.day, payments: r.payments, sales_paisa: r.sales, refunds_paisa: r.refunds }))), `sales-${days}-days.csv`);
}
