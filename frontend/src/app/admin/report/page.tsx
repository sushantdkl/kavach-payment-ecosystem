import type { Metadata } from "next";
import { ButtonLink } from "@/components/ui/button";
import { Empty, PageTitle, Panel } from "@/components/ui/panel";
import { Filters, Table } from "@/components/ui/table";
import { count, onDay } from "@/lib/format";
import { rupees } from "@/lib/money";
import { periods, readDays } from "@/lib/report";
import { load } from "@/services/payment-api";
import type { PlatformDay } from "@/types/payment";

export const metadata: Metadata = { title: "Report" };

export default async function AdminReportPage({ searchParams }: PageProps<"/admin/report">) {
  const days = readDays((await searchParams).days);
  const rows = await load<PlatformDay[]>(`/v1/admin/report?days=${days}`);
  const busy = rows.filter((r) => r.payments || r.transfers || r.refunds || r.added).reverse();
  return (
    <>
      <PageTitle
        action={
          <>
            <Filters label="Period" options={periods} current={String(days)} href={(d) => `?days=${d}`} />
            <ButtonLink href={`/admin/report/export?days=${days}`} look="quiet" size="small" file>
              Download CSV
            </ButtonLink>
          </>
        }
      >
        Report
      </PageTitle>
      <Panel flush>
        {busy.length ? (
          <Table
            label="Activity by day"
            rows={busy}
            id={(r) => r.day}
            columns={[
              { name: "Day", cell: (r) => onDay(r.day) },
              { name: "Payments", right: true, cell: (r) => count(r.payments) },
              { name: "Paid, Rs.", right: true, cell: (r) => rupees(r.volume) },
              { name: "Transfers", right: true, cell: (r) => count(r.transfers) },
              { name: "Sent, Rs.", right: true, cell: (r) => rupees(r.transferred) },
              { name: "Returned, Rs.", right: true, cell: (r) => rupees(r.refunds) },
              { name: "Added, Rs.", right: true, cell: (r) => rupees(r.added) },
            ]}
          />
        ) : (
          <Empty title="No activity in this period" />
        )}
      </Panel>
    </>
  );
}
