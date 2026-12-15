import type { Metadata } from "next";
import { Empty, PageTitle, Panel } from "@/components/ui/panel";
import { type Column, Filters, More, Table } from "@/components/ui/table";
import { StateTag } from "@/components/ui/tag";
import { MerchantForm } from "@/features/administration/forms";
import { onDay } from "@/lib/format";
import { rupees } from "@/lib/money";
import { currentSession } from "@/lib/session";
import { load } from "@/services/payment-api";
import type { MerchantRow, Page } from "@/types/payment";

export const metadata: Metadata = { title: "Shops" };

const states: [string, string][] = [
  ["", "All"],
  ["pending", "In review"],
  ["approved", "Approved"],
  ["suspended", "Suspended"],
  ["declined", "Declined"],
];

export default async function MerchantsPage({ searchParams }: PageProps<"/admin/merchants">) {
  const [{ status: wanted, offset }, me] = await Promise.all([searchParams, currentSession()]);
  const status = states.some(([s]) => s === wanted) ? String(wanted) : "";
  const query = new URLSearchParams({ limit: "25", offset: /^\d+$/.test(String(offset)) ? String(offset) : "0", ...(status && { status }) });
  const { items, next } = await load<Page<MerchantRow>>(`/v1/admin/merchants?${query}`);
  const columns: Column<MerchantRow>[] = [
    {
      name: "Shop",
      cell: (m) => (
        <>
          <span className="font-semibold">{m.name}</span>
          <span className="block text-[13px] text-muted">{m.category}</span>
        </>
      ),
    },
    { name: "Owner", cell: (m) => m.owner },
    { name: "Asked", cell: (m) => <span className="whitespace-nowrap">{onDay(m.created_at)}</span> },
    { name: "State", cell: (m) => <StateTag state={m.status} /> },
    { name: "Balance, Rs.", right: true, cell: (m) => rupees(m.balance) },
  ];
  if (me.permissions.includes("decide_merchant")) {
    columns.push({ name: "Decision", right: true, cell: (m) => <MerchantForm id={m.id} status={m.status} /> });
  }
  return (
    <>
      <PageTitle>Shops</PageTitle>
      <Panel flush action={<Filters label="State" options={states} current={status} href={(s) => (s ? `?status=${s}` : "?")} />}>
        {items.length ? <Table label="Shops" rows={items} id={(m) => m.id} columns={columns} /> : <Empty title="Nothing to show" />}
        <More href={next && `?${new URLSearchParams({ ...(status && { status }), offset: next })}`} />
      </Panel>
    </>
  );
}
