import { TextLink, Table, type Column } from "@/components/ui/table";
import { StateTag } from "@/components/ui/tag";
import { onDayAtTime } from "@/lib/format";
import { rupees } from "@/lib/money";
import type { Payment } from "@/types/payment";

export function PaymentsTable({ items, staff }: { items: Payment[]; staff?: boolean }) {
  const columns: Column<Payment>[] = [
    {
      name: "Payment",
      cell: (p) => (
        <>
          <span className="block">
            {staff ? <span className="font-semibold">{p.description}</span> : <TextLink href={`/merchant/payments/${p.reference}`}>{p.description}</TextLink>}
          </span>
          <span className="font-mono text-[12px] text-muted">{p.reference}</span>
        </>
      ),
    },
    ...(staff ? [{ name: "Shop", cell: (p: Payment) => p.merchant }] : []),
    { name: "Customer", cell: (p) => p.payer ?? "–" },
    { name: "Created", cell: (p) => <span className="whitespace-nowrap">{onDayAtTime(p.created_at)}</span> },
    { name: "State", cell: (p) => <StateTag state={p.state} /> },
    {
      name: "Amount, Rs.",
      right: true,
      cell: (p) => (
        <>
          <span className="font-semibold">{rupees(p.amount)}</span>
          {p.refunded > 0 && <span className="block text-[13px] text-muted">{rupees(p.refunded)} returned</span>}
        </>
      ),
    },
  ];
  return <Table label="Payments" columns={columns} rows={items} id={(p) => p.reference} />;
}

export const paymentStates: [string, string][] = [
  ["", "All"],
  ["created", "Waiting"],
  ["completed", "Paid"],
  ["expired", "Expired"],
  ["cancelled", "Cancelled"],
];
