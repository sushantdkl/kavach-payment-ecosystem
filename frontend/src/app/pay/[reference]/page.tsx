import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Brand } from "@/components/ui/brand";
import { ButtonLink } from "@/components/ui/button";
import { Details, Notice } from "@/components/ui/panel";
import { reviewToken } from "@/features/payments/review";
import { PayForm } from "@/features/payments/forms";
import { onDayAtTime } from "@/lib/format";
import { rupees } from "@/lib/money";
import { currentSession } from "@/lib/session";
import { call, load } from "@/services/payment-api";
import type { Checkout, Wallet } from "@/types/payment";

export const metadata: Metadata = { title: "Pay" };

const closed = {
  completed: "This has already been paid.",
  cancelled: "The shop cancelled this request.",
  expired: "This request has expired. Ask the shop for a new one.",
};

export default async function CheckoutPage({ params }: PageProps<"/pay/[reference]">) {
  const { reference } = await params;
  const [found, wallet, session, security] = await Promise.all([
    call<Checkout>(`/v1/payments/${encodeURIComponent(reference)}`),
    load<Wallet>("/v1/wallet"),
    currentSession(),
    load<{ pin: boolean }>("/v1/auth/security"),
  ]);
  if (!found.ok) {
    if ([404, 422].includes(found.problem.status)) notFound();
    throw new Error(found.problem.message);
  }
  const p = found.data;
  const problem =
    p.state !== "created" ? closed[p.state] : p.merchant_open ? null : "This shop cannot take payments at the moment.";
  const short = wallet.balance < p.amount;
  return (
    <div className="mx-auto max-w-[480px] px-6 py-10">
      <Link href="/customer" className="mb-10 inline-block rounded-md">
        <Brand />
      </Link>
      <main className="rounded-lg border border-border bg-surface p-8">
        <p className="text-muted">
          {p.merchant} · {p.category}
        </p>
        <h1 className="mt-1 text-[34px] leading-[42px] tabular-nums">Rs. {rupees(p.amount)}</h1>
        <div className="my-6">
          <Details
            rows={[
              ["For", p.description],
              ["Pay before", onDayAtTime(p.expires_at)],
              ["From", session.full_name],
              ["Your balance", `Rs. ${rupees(wallet.balance)}`],
            ]}
          />
        </div>
        {problem ? (
          <Notice>{problem}</Notice>
        ) : short ? (
          <div className="grid gap-4">
            <Notice tone="warn">Your balance is too low for this payment.</Notice>
            <ButtonLink href="/customer/add" wide>
              Add money
            </ButtonLink>
          </div>
        ) : security.pin ? (
          <PayForm reference={p.reference} amount={p.amount} token={await reviewToken(p.reference, p.amount)} />
        ) : (
          <ButtonLink href="/customer/security">Set up MPIN to pay</ButtonLink>
        )}
      </main>
      <p className="mt-6 text-center text-[13px] text-muted">Sandbox. No real money is moved.</p>
    </div>
  );
}
