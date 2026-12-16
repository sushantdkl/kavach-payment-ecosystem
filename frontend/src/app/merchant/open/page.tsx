import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { PageTitle } from "@/components/ui/panel";
import { OpenShopForm } from "@/features/merchants/forms";
import { call } from "@/services/payment-api";

export const metadata: Metadata = { title: "Open a shop" };

export default async function OpenPage() {
  if ((await call("/v1/merchant")).ok) redirect("/merchant");
  return (
    <div className="form-sheet">
      <PageTitle note="Take payments by link or QR code. A member of staff checks every new shop first.">
        Open a shop
      </PageTitle>
      <OpenShopForm />
    </div>
  );
}
