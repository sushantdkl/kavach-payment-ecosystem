import type { Metadata } from "next";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";
import { Print } from "@/components/shared/copy";
import { Details, Notice } from "@/components/ui/panel";
import { TextLink } from "@/components/ui/table";
import { kindOf } from "@/features/transactions/movements";
import { onDayAtTime } from "@/lib/format";
import { rupees } from "@/lib/money";
import { currentSession } from "@/lib/session";
import { call } from "@/services/payment-api";
import type { Movement } from "@/types/payment";

export const metadata: Metadata = { title: "Receipt" };

export default async function ReceiptPage({ params, searchParams }: PageProps<"/customer/history/[id]">) {
  const [{ id }, { done }, session] = await Promise.all([params, searchParams, currentSession()]);
  const result = await call<Movement>(`/v1/transactions/${encodeURIComponent(id)}`);
  if (!result.ok) {
    if ([404, 422].includes(result.problem.status)) notFound();
    throw new Error(result.problem.message);
  }
  const m = result.data;
  const away = m.amount < 0;
  const rows: [string, ReactNode][] = [
    ["Type", kindOf(m)],
    [away ? "To" : "From", m.counterparty],
    [away ? "From" : "To", session.full_name],
    ["When", onDayAtTime(m.created_at)],
    ["Balance after", `Rs. ${rupees(m.balance_after)}`],
  ];
  if (m.note) rows.push(["Note", m.note]);
  if (m.payment_reference)
    rows.push([
      "Payment reference",
      <span key="r" className="font-mono text-[13px] break-all">
        {m.payment_reference}
      </span>,
    ]);
  rows.push([
    "Transaction",
    <span key="t" className="font-mono text-[13px] break-all">
      {m.id}
    </span>,
  ]);
  return (
    <div className="mx-auto max-w-[560px]">
      {done && (
        <div className="no-print mb-6">
          <Notice tone="good">Transaction confirmed.</Notice>
        </div>
      )}
      <article className="rounded-lg border border-border bg-surface p-5 sm:p-8">
        <h1 className="text-[13px] leading-5 font-normal tracking-normal text-muted">Receipt</h1>
        <p className="mt-1 mb-6 text-[clamp(22px,5vw,32px)] leading-10 font-medium tracking-[-0.02em] tabular-nums">
          Rs. {rupees(Math.abs(m.amount))}
        </p>
        <Details rows={rows} />
        <p className="mt-6 text-[13px] text-muted">Kavach Pay sandbox. No real money was moved.</p>
      </article>
      <div className="no-print mt-6 flex flex-wrap items-center gap-6">
        <Print />
        <TextLink href="/customer/history">All activity</TextLink>
      </div>
    </div>
  );
}
