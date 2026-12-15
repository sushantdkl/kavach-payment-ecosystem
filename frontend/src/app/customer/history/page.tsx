import type { Metadata } from "next";
import { Empty, PageTitle, Panel } from "@/components/ui/panel";
import { Filters, More } from "@/components/ui/table";
import { Movements } from "@/features/transactions/movements";
import { load } from "@/services/payment-api";
import type { Movement, Page } from "@/types/payment";

export const metadata: Metadata = { title: "History" };

const kinds: [string, string][] = [
  ["", "All"],
  ["transfer", "Transfers"],
  ["payment", "Payments"],
  ["refund", "Refunds"],
  ["top_up", "Added"],
];

export default async function HistoryPage({ searchParams }: PageProps<"/customer/history">) {
  const { kind: wanted, before } = await searchParams;
  const kind = kinds.some(([k]) => k === wanted) ? String(wanted) : "";
  const query = new URLSearchParams({ limit: "25" });
  if (kind) query.set("kind", kind);
  if (typeof before === "string" && /^\d+$/.test(before)) query.set("before", before);
  const { items, next } = await load<Page<Movement>>(`/v1/transactions?${query}`);
  return (
    <>
      <PageTitle>History</PageTitle>
      <Panel flush action={<Filters label="Kind of activity" options={kinds} current={kind} href={(k) => (k ? `?kind=${k}` : "?")} />}>
        {items.length ? <Movements items={items} /> : <Empty title="Nothing to show">{kind ? "Try another kind of activity." : "Your transfers and payments will be listed here."}</Empty>}
        <More href={next && `?${new URLSearchParams({ ...(kind && { kind }), before: next })}`} />
      </Panel>
    </>
  );
}
