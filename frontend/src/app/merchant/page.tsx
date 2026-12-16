import type { Metadata } from "next";
import { ButtonLink } from "@/components/ui/button";
import { Empty, Figures, Notice, PageTitle, Panel } from "@/components/ui/panel";
import { TextLink } from "@/components/ui/table";
import { StateTag } from "@/components/ui/tag";
import { currentShop } from "@/features/merchants/shop";
import { PaymentsTable } from "@/features/payments/table";
import { count } from "@/lib/format";
import { rupees } from "@/lib/money";
import { load } from "@/services/payment-api";
import type { Page, Payment } from "@/types/payment";

export const metadata: Metadata = { title: "Your shop" };

const explain = {
  pending: "We are checking your shop. You can take payments as soon as it is approved.",
  declined: "Your shop was not approved, so it cannot take payments.",
  suspended: "Your shop is suspended and cannot take new payments.",
};

export default async function ShopPage() {
  const shop = await currentShop();
  const recent = await load<Page<Payment>>("/v1/merchant/payments?limit=8");
  return (
    <>
      <PageTitle
        note={shop.category}
        action={
          shop.status === "approved" && (
            <>
              <ButtonLink href="/merchant/qr" look="quiet">
                Shop QR
              </ButtonLink>
              <ButtonLink href="/merchant/new">New payment</ButtonLink>
            </>
          )
        }
      >
        {shop.name}
      </PageTitle>
      <div className="grid gap-6">
        {shop.status !== "approved" && (
          <Notice tone={shop.status === "pending" ? "warn" : "bad"}>{explain[shop.status]}</Notice>
        )}
        <Figures
          items={[
            { label: "Available balance", value: `Rs. ${rupees(shop.balance)}` },
            { label: "Sales today", value: `Rs. ${rupees(shop.sales_today)}` },
            { label: "Payments today", value: count(shop.payments_today) },
            { label: "Status", value: <StateTag state={shop.status} /> },
          ]}
        />
        <Panel
          title="Recent payments"
          action={recent.items.length > 0 && <TextLink href="/merchant/payments">See all</TextLink>}
          flush
        >
          {recent.items.length ? (
            <PaymentsTable items={recent.items} />
          ) : (
            <Empty title="No payments yet">Create a payment link and show its QR code to a customer.</Empty>
          )}
        </Panel>
      </div>
    </>
  );
}
