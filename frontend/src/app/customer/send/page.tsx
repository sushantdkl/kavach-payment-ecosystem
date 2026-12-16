import type { Metadata } from "next";
import { PageTitle } from "@/components/ui/panel";
import { SendForm } from "@/features/wallet/send-form";
import { rupees } from "@/lib/money";
import { ButtonLink } from "@/components/ui/button";
import { call, load } from "@/services/payment-api";
import type { Wallet } from "@/types/payment";

export const metadata: Metadata = { title: "Send money" };

export default async function SendPage({ searchParams }: PageProps<"/customer/send">) {
  const { to, amount } = await searchParams;
  const [wallet, security] = await Promise.all([
    load<Wallet>("/v1/wallet"),
    load<{ pin: boolean }>("/v1/auth/security"),
  ]);
  const id = typeof to === "string" && /^K[PM][0-9]{10}$/.test(to) ? to : undefined;
  const recipient = id ? await call<{ name: string; about: string }>("/v1/recipients?to=" + id) : null;
  const typed =
    typeof amount === "string" && /^[0-9]{1,10}$/.test(amount) && Number(amount) > 0 && Number(amount) <= 1_000_000_000
      ? rupees(Number(amount))
      : undefined;
  return (
    <div className="form-sheet">
      <PageTitle note={`Your balance is Rs. ${rupees(wallet.balance)}.`}>Send money</PageTitle>
      {recipient && (
        <p className="mb-4 rounded-md bg-sunken p-4">
          {recipient.ok ? recipient.data.name + " " + recipient.data.about : recipient.problem.message}
        </p>
      )}
      {amount !== undefined && !typed && <p role="alert">Invalid amount. Check with the recipient.</p>}
      {security.pin ? (
        <SendForm key={String(id) + typed} to={id} amount={typed} />
      ) : (
        <ButtonLink href="/customer/security">Set up MPIN to pay</ButtonLink>
      )}
    </div>
  );
}
