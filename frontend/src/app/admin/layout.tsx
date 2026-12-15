import type { ReactNode } from "react";
import { Shell } from "@/components/layouts/shell";
import { needs } from "@/lib/session";

const tabs: [string, string][] = [
  ["/admin", "Overview"],
  ["/admin/customers", "Customers"],
  ["/admin/merchants", "Shops"],
  ["/admin/payments", "Payments"],
  ["/admin/ledger", "Ledger"],
  ["/admin/report", "Report"],
  ["/admin/audit", "Audit log"],
];

export default async function Layout({ children }: { children: ReactNode }) {
  await needs("see");
  return <Shell tabs={tabs}>{children}</Shell>;
}
