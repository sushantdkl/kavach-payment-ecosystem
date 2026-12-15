import type { ReactNode } from "react";
import { Shell } from "@/components/layouts/shell";
import { needs } from "@/lib/session";

const tabs: [string, string][] = [
  ["/kavach", "Overview"],
  ["/kavach/services/backend-auth", "Sign-in service"],
  ["/kavach/services/backend-payments", "Payment service"],
  ["/kavach/models", "Models"],
  ["/kavach/decisions", "Decisions"],
  ["/kavach/experiments", "Experiments"],
  ["/kavach/events", "Changes"],
];

export default async function Layout({ children }: { children: ReactNode }) {
  await needs("see_kavach");
  return <Shell tabs={tabs}>{children}</Shell>;
}
