import { IconArrowDownLeft, IconArrowUpRight } from "@tabler/icons-react";
import Link from "next/link";
import { onDayAtTime } from "@/lib/format";
import { rupees } from "@/lib/money";
import type { Movement, MovementKind } from "@/types/payment";

const kinds: Record<MovementKind, string> = {
  top_up: "Added",
  transfer: "Transfer",
  payment: "Payment",
  refund: "Refund",
};

export const kindOf = (m: Pick<Movement, "kind" | "amount">) =>
  m.kind === "transfer" ? (m.amount < 0 ? "Sent" : "Received") : kinds[m.kind];

export function Movements({ items, linked = true }: { items: Movement[]; linked?: boolean }) {
  return (
    <ul>
      {items.map((m) => {
        const row = (
          <span className="flex items-center justify-between gap-3 px-4 sm:px-6 py-4">
            <span className="hidden size-10 shrink-0 place-items-center rounded-full bg-bg sm:grid" aria-hidden>
              {m.amount > 0 ? <IconArrowDownLeft size={19} className="text-pos" /> : <IconArrowUpRight size={19} />}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-semibold">{m.counterparty}</span>
              <span className="block truncate text-[13px] text-muted">
                {kindOf(m)} · {onDayAtTime(m.created_at)}
                {m.note && ` · ${m.note}`}
              </span>
            </span>
            <span className={`shrink-0 font-semibold tabular-nums ${m.amount > 0 ? "text-pos" : ""}`}>
              {m.amount > 0 ? "+" : ""}
              {rupees(m.amount)}
            </span>
          </span>
        );
        return (
          <li key={m.position} className="border-b border-border last:border-0">
            {linked ? (
              <Link href={`/customer/history/${m.id}`} className="block hover:bg-bg">
                {row}
              </Link>
            ) : (
              row
            )}
          </li>
        );
      })}
    </ul>
  );
}
