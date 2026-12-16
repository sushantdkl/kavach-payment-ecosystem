import type { Metadata } from "next";
import { PageTitle } from "@/components/ui/panel";
import { AddForm } from "@/features/wallet/add-form";
import { rupees } from "@/lib/money";
import { load } from "@/services/payment-api";
import type { Wallet } from "@/types/payment";

export const metadata: Metadata = { title: "Add money" };

export default async function AddPage() {
  const wallet = await load<Wallet>("/v1/wallet");
  return (
    <div className="form-sheet">
      <PageTitle note="This is sandbox money from the platform itself. No bank or card is involved.">
        Add money
      </PageTitle>
      <AddForm hint={`You can add Rs. ${rupees(wallet.top_up_left_today)} more today.`} />
    </div>
  );
}
