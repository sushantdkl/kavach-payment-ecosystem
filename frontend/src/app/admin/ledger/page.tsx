import type { Metadata } from "next";
import { Empty, Figures, Notice, PageTitle, Panel } from "@/components/ui/panel";
import { Table } from "@/components/ui/table";
import { Tag } from "@/components/ui/tag";
import { ReconcileForm } from "@/features/administration/forms";
import { count, onDayAtTime, words } from "@/lib/format";
import { rupees } from "@/lib/money";
import { currentSession } from "@/lib/session";
import { load } from "@/services/payment-api";
import type { Reconciliation } from "@/types/payment";

export const metadata: Metadata = { title: "Ledger" };

export default async function LedgerPage() {
  const [checks, me] = await Promise.all([load<Reconciliation[]>("/v1/admin/reconciliations"), currentSession()]);
  const last = checks[0];
  return (
    <>
      <PageTitle
        note="Every movement is written twice, once for each side, so all balances together must be zero. The check also compares payments, refunds and transfers with the ledger."
        action={me.permissions.includes("check_ledger") && <ReconcileForm />}
      >
        Ledger
      </PageTitle>
      <div className="grid gap-6">
        {last && (
          <>
            <Notice tone={last.findings.length ? "bad" : "good"}>
              {last.findings.length ? `The last check found ${last.findings.length} disagreements.` : "The last check found no disagreement."} {onDayAtTime(last.created_at)}.
            </Notice>
            <Figures
              items={[
                { label: "Transactions checked", value: count(last.checked.transactions) },
                { label: "Entries checked", value: count(last.checked.entries) },
                { label: "Accounts checked", value: count(last.checked.accounts) },
                { label: "Sum of all balances", value: `Rs. ${rupees(last.checked.sum_of_all_balances)}` },
              ]}
            />
          </>
        )}
        {last && last.findings.length > 0 && (
          <Panel title="Disagreements" flush>
            <Table
              label="Disagreements"
              rows={last.findings}
              id={(f) => f.check + f.subject}
              columns={[
                { name: "Check", cell: (f) => words(f.check) },
                { name: "Subject", cell: (f) => <span className="font-mono text-[13px]">{f.subject}</span> },
                { name: "Difference, Rs.", right: true, cell: (f) => rupees(f.difference) },
              ]}
            />
          </Panel>
        )}
        <Panel title="Earlier checks" flush>
          {checks.length ? (
            <Table
              label="Ledger checks"
              rows={checks}
              id={(c) => c.id}
              columns={[
                { name: "When", cell: (c) => onDayAtTime(c.created_at) },
                { name: "Started by", cell: (c) => c.run_by ?? "Schedule" },
                { name: "Result", cell: (c) => <Tag tone={c.findings.length ? "bad" : "good"}>{c.findings.length ? `${c.findings.length} problems` : "Agrees"}</Tag> },
                { name: "Transactions", right: true, cell: (c) => count(c.checked.transactions) },
              ]}
            />
          ) : (
            <Empty title="The ledger was never checked" />
          )}
        </Panel>
      </div>
    </>
  );
}
