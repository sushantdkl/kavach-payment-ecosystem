import type { Metadata } from "next";
import { PageTitle } from "@/components/ui/panel";
import { SendForm } from "@/features/wallet/send-form";
import { rupees } from "@/lib/money";
import { load } from "@/services/payment-api";
import type { Wallet } from "@/types/payment";

export const metadata: Metadata = { title: "Send money" };

export default async function SendPage() {
  const wallet = await load<Wallet>("/v1/wallet");
  return (
    <div className="max-w-[440px]">
      <PageTitle note={`Your balance is Rs. ${rupees(wallet.balance)}.`}>Send money</PageTitle>
      <SendForm />
    </div>
  );
}
