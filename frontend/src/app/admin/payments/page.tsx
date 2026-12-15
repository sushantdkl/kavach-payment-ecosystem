import type { Metadata } from "next";
import { Button } from "@/components/ui/button";
import { Empty, PageTitle, Panel } from "@/components/ui/panel";
import { Filters, More } from "@/components/ui/table";
import { PaymentsTable, paymentStates } from "@/features/payments/table";
import { load } from "@/services/payment-api";
import type { Page, Payment } from "@/types/payment";

export const metadata: Metadata = { title: "Payments" };

export default async function AdminPaymentsPage({ searchParams }: PageProps<"/admin/payments">) {
  const { state: wanted, before, search: typed } = await searchParams;
  const state = paymentStates.some(([s]) => s === wanted) ? String(wanted) : "";
  const search = typeof typed === "string" ? typed.slice(0, 100) : "";
  const kept = { ...(state && { state }), ...(search && { search }) };
  const query = new URLSearchParams({ limit: "25", ...kept, ...(typeof before === "string" && { before }) });
  const { items, next } = await load<Page<Payment>>(`/v1/admin/payments?${query}`);
  return (
    <>
      <PageTitle
        action={
          <form className="flex gap-2">
            {state && <input type="hidden" name="state" value={state} />}
            <input name="search" type="search" aria-label="Shop or reference" placeholder="Shop or reference" defaultValue={search} className="h-9 w-56 rounded-md border border-border bg-surface px-3 text-[13px]" />
            <Button size="small" look="quiet">
              Search
            </Button>
          </form>
        }
      >
        Payments
      </PageTitle>
      <Panel flush action={<Filters label="State" options={paymentStates} current={state} href={(s) => `?${new URLSearchParams({ ...(s && { state: s }), ...(search && { search }) })}`} />}>
        {items.length ? <PaymentsTable items={items} staff /> : <Empty title="Nothing to show" />}
        <More href={next && `?${new URLSearchParams({ ...kept, before: next })}`} />
      </Panel>
    </>
  );
}
