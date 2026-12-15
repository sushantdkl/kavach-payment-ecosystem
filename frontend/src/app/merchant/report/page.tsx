import type { Metadata } from "next";
import { ButtonLink } from "@/components/ui/button";
import { Empty, Figures, PageTitle, Panel } from "@/components/ui/panel";
import { Filters, Table } from "@/components/ui/table";
import { currentShop } from "@/features/merchants/shop";
import { count, onDay } from "@/lib/format";
import { rupees } from "@/lib/money";
import { periods, readDays } from "@/lib/report";
import { load } from "@/services/payment-api";
import type { SalesDay } from "@/types/payment";

export const metadata: Metadata = { title: "Report" };

export default async function ReportPage({ searchParams }: PageProps<"/merchant/report">) {
  await currentShop();
  const days = readDays((await searchParams).days);
  const rows = await load<SalesDay[]>(`/v1/merchant/report?days=${days}`);
  const sum = (key: "payments" | "sales" | "refunds") => rows.reduce((total, r) => total + r[key], 0);
  const busy = rows.filter((r) => r.payments || r.refunds).reverse();
  return (
    <>
      <PageTitle
        action={
          <>
            <Filters label="Period" options={periods} current={String(days)} href={(d) => `?days=${d}`} />
            <ButtonLink href={`/merchant/report/export?days=${days}`} look="quiet" size="small" file>
              Download CSV
            </ButtonLink>
          </>
        }
      >
        Report
      </PageTitle>
      <div className="grid gap-6">
        <Figures
          items={[
            { label: "Payments", value: count(sum("payments")) },
            { label: "Sales", value: `Rs. ${rupees(sum("sales"))}` },
            { label: "Returned", value: `Rs. ${rupees(sum("refunds"))}` },
            { label: "Net", value: `Rs. ${rupees(sum("sales") - sum("refunds"))}` },
          ]}
        />
        <Panel title="By day" flush>
          {busy.length ? (
            <Table
              label="Sales by day"
              rows={busy}
              id={(r) => r.day}
              columns={[
                { name: "Day", cell: (r) => onDay(r.day) },
                { name: "Payments", right: true, cell: (r) => count(r.payments) },
                { name: "Sales, Rs.", right: true, cell: (r) => rupees(r.sales) },
                { name: "Returned, Rs.", right: true, cell: (r) => rupees(r.refunds) },
              ]}
            />
          ) : (
            <Empty title="No sales in this period" />
          )}
        </Panel>
      </div>
    </>
  );
}
