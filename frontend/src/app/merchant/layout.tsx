import type { ReactNode } from "react";
import { Shell } from "@/components/layouts/shell";

const tabs: [string, string][] = [
  ["/merchant", "Overview"],
  ["/merchant/new", "New payment"],
  ["/merchant/payments", "Payments"],
  ["/merchant/qr", "Shop QR"],
  ["/merchant/report", "Report"],
  ["/merchant/developers", "Developers"],
];

export default function Layout({ children }: { children: ReactNode }) {
  return <Shell tabs={tabs}>{children}</Shell>;
}
