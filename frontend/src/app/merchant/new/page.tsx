import type { Metadata } from "next";
import { Notice, PageTitle } from "@/components/ui/panel";
import { AskPaymentForm } from "@/features/merchants/forms";
import { currentShop } from "@/features/merchants/shop";

export const metadata: Metadata = { title: "New payment" };

export default async function NewPage() {
  const shop = await currentShop();
  return (
    <div className="form-sheet">
      <PageTitle>New payment</PageTitle>
      {shop.status === "approved" ? (
        <AskPaymentForm />
      ) : (
        <Notice tone="warn">Your shop cannot take payments until it is approved.</Notice>
      )}
    </div>
  );
}
