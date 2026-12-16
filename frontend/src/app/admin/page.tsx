import { currentSession } from "@/lib/session";
import { Panel } from "@/components/ui/panel";
import type { Metadata } from "next";
import { Figures, Notice, PageTitle } from "@/components/ui/panel";
import { TextLink } from "@/components/ui/table";
import { count, onDayAtTime } from "@/lib/format";
import { rupees } from "@/lib/money";
import { load } from "@/services/payment-api";
import type { Overview, Reconciliation } from "@/types/payment";

export const metadata: Metadata = { title: "Administration" };

export default async function AdminPage() {
  const [o, checks] = await Promise.all([
    load<Overview>("/v1/admin/overview"),
    load<Reconciliation[]>("/v1/admin/reconciliations"),
  ]);
  const me = await currentSession();
  const last = checks[0];
  return (
    <>
      <PageTitle>Administration</PageTitle>
      <div className="grid gap-6">
        {o.waiting_merchants > 0 && (
          <Notice tone="warn">
            {o.waiting_merchants === 1 ? "One shop is" : `${o.waiting_merchants} shops are`} waiting for a decision.{" "}
            <TextLink href="/admin/merchants?status=pending">Review</TextLink>
          </Notice>
        )}
        <Figures
          items={[
            { label: "Customers", value: count(o.customers) },
            { label: "Approved shops", value: count(o.merchants) },
            { label: "Payments today", value: count(o.payments_today), note: `Rs. ${rupees(o.volume_today)}` },
            { label: "Transfers today", value: count(o.transfers_today) },
          ]}
        />
        <Figures
          items={[
            { label: "Held for customers and shops", value: `Rs. ${rupees(o.held)}` },
            {
              label: "Last ledger check",
              value: last ? (last.findings.length ? `${last.findings.length} problems` : "Books agree") : "Never",
              note: last ? onDayAtTime(last.created_at) : "Start one on the Ledger page.",
            },
          ]}
        />
        <Panel title="Operations">
          <div className="flex flex-wrap gap-x-6 gap-y-4">
            <TextLink href="/admin/merchants?status=pending">Shop reviews ({o.waiting_merchants})</TextLink>
            <TextLink href="/admin/ledger">Reconcile ledger</TextLink>
            <TextLink href="/admin/audit">Audit log</TextLink>
            {me.permissions.includes("see_kavach") && <TextLink href="/kavach">Platform health</TextLink>}
          </div>
        </Panel>
      </div>
    </>
  );
}
