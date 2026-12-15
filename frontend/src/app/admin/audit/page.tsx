import type { Metadata } from "next";
import { Empty, PageTitle, Panel } from "@/components/ui/panel";
import { More, Table } from "@/components/ui/table";
import { onDayAtTime, words } from "@/lib/format";
import { load } from "@/services/payment-api";
import type { AuditRow, Page } from "@/types/payment";

export const metadata: Metadata = { title: "Audit log" };

const detail = (d: Record<string, unknown>) => Object.entries(d).map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : v}`).join(", ");

export default async function AuditPage({ searchParams }: PageProps<"/admin/audit">) {
  const { before } = await searchParams;
  const query = new URLSearchParams({ limit: "50", ...(/^\d+$/.test(String(before)) && { before: String(before) }) });
  const { items, next } = await load<Page<AuditRow>>(`/v1/admin/audit?${query}`);
  return (
    <>
      <PageTitle note="Nobody can change or delete these lines, not even through the platform's own database account.">Audit log</PageTitle>
      <Panel flush>
        {items.length ? (
          <Table
            label="Audit log"
            rows={items}
            id={(r) => r.id}
            columns={[
              { name: "When", cell: (r) => <span className="whitespace-nowrap">{onDayAtTime(r.created_at)}</span> },
              { name: "Who", cell: (r) => r.actor },
              { name: "What", cell: (r) => <span className="font-semibold">{words(r.action)}</span> },
              { name: "Subject", cell: (r) => <span className="font-mono text-[12px] break-all">{r.target}</span> },
              { name: "Details", cell: (r) => <span className="text-[13px]">{detail(r.detail) || "–"}</span> },
            ]}
          />
        ) : (
          <Empty title="Nothing was recorded yet" />
        )}
        <More href={next && `?before=${next}`} />
      </Panel>
    </>
  );
}
