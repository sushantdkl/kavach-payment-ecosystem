import type { Metadata } from "next";
import { ButtonLink } from "@/components/ui/button";
import { Empty, Panel } from "@/components/ui/panel";
import { TextLink } from "@/components/ui/table";
import { Movements } from "@/features/transactions/movements";
import { rupees } from "@/lib/money";
import { load } from "@/services/payment-api";
import type { Movement, Page, Wallet } from "@/types/payment";

export const metadata: Metadata = { title: "Home" };

export default async function HomePage() {
  const [wallet, recent] = await Promise.all([
    load<Wallet>("/v1/wallet"),
    load<Page<Movement>>("/v1/transactions?limit=6"),
  ]);
  return (
    <>
      <h1 className="sr-only">Home</h1>
      <div className="grid items-start gap-6 lg:grid-cols-[5fr_6fr]">
        <section className="relative overflow-hidden rounded-lg bg-ink p-8 text-onink">
          <div
            aria-hidden="true"
            className="absolute inset-y-0 right-0 w-3/5 bg-[url(/lattice.svg)] bg-[length:720px] bg-right-top [mask-image:linear-gradient(to_right,transparent,black)]"
          />
          <div className="relative">
            <p className="text-onink/70">Balance</p>
            <p className="mt-1 text-[38px] leading-[46px] font-medium tracking-[-0.02em] break-words tabular-nums">
              Rs. {rupees(wallet.balance)}
            </p>
            <p className="mt-14 max-w-[38ch] text-[13px] text-onink/70">
              Sandbox money. It has no value outside this platform.
            </p>
          </div>
        </section>
        <Panel title="Recent activity" action={recent.items.length > 0 && <TextLink href="/customer/history">See all</TextLink>} flush>
          {recent.items.length ? (
            <Movements items={recent.items} />
          ) : (
            <Empty title="No activity yet">Add sandbox money to start sending and paying.</Empty>
          )}
        </Panel>
        <div className="flex flex-wrap gap-3 lg:row-start-2">
          <ButtonLink href="/customer/send">Send money</ButtonLink>
          <ButtonLink href="/customer/pay" look="quiet">
            Pay a shop
          </ButtonLink>
          <ButtonLink href="/customer/add" look="quiet">
            Add money
          </ButtonLink>
        </div>
      </div>
    </>
  );
}
