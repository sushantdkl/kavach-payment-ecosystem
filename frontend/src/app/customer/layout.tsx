import type { ReactNode } from "react";
import { Shell } from "@/components/layouts/shell";

const tabs: [string, string][] = [
  ["/customer", "Home"],
  ["/customer/send", "Send"],
  ["/customer/pay", "Pay a shop"],
  ["/customer/add", "Add money"],
  ["/customer/history", "History"],
  ["/customer/security", "Account and security"],
];

export default function Layout({ children }: { children: ReactNode }) {
  return <Shell tabs={tabs}>{children}</Shell>;
}
