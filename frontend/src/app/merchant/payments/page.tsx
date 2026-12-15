import type { Metadata } from "next";
import { Empty, PageTitle, Panel } from "@/components/ui/panel";
import { Filters, More } from "@/components/ui/table";
import { currentShop } from "@/features/merchants/shop";
import { PaymentsTable, paymentStates } from "@/features/payments/table";
import { load } from "@/services/payment-api";
import type { Page, Payment } from "@/types/payment";

export const metadata: Metadata = { title: "Payments" };

export default async function PaymentsPage({ searchParams }: PageProps<"/merchant/payments">) {
  await currentShop();
  const { state: wanted, before } = await searchParams;
  const state = paymentStates.some(([s]) => s === wanted) ? String(wanted) : "";
  const query = new URLSearchParams({ limit: "25", ...(state && { state }), ...(typeof before === "string" && { before }) });
  const { items, next } = await load<Page<Payment>>(`/v1/merchant/payments?${query}`);
  return (
    <>
      <PageTitle>Payments</PageTitle>
      <Panel flush action={<Filters label="State" options={paymentStates} current={state} href={(s) => (s ? `?state=${s}` : "?")} />}>
        {items.length ? <PaymentsTable items={items} /> : <Empty title="Nothing to show" />}
        <More href={next && `?${new URLSearchParams({ ...(state && { state }), before: next })}`} />
      </Panel>
    </>
  );
}
