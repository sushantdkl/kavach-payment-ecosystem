import type { Metadata } from "next";
import { PageTitle } from "@/components/ui/panel";
import { FindForm } from "@/features/payments/forms";

export const metadata: Metadata = { title: "Pay a shop" };

export default function PayPage() {
  return (
    <div className="max-w-[440px]">
      <PageTitle>Pay a shop</PageTitle>
      <FindForm />
    </div>
  );
}
