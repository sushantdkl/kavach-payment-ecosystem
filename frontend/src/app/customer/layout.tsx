import type { ReactNode } from "react";
import { Shell } from "@/components/layouts/shell";

const tabs: [string, string][] = [
  ["/customer", "Wallet"],
  ["/customer/send", "Send"],
  ["/customer/receive", "Receive"],
  ["/customer/pay", "Scan & pay"],
  ["/customer/add", "Add money"],
  ["/customer/history", "History"],
  ["/customer/security", "Account and security"],
];

export default function Layout({ children }: { children: ReactNode }) {
  return <Shell tabs={tabs}>{children}</Shell>;
}
