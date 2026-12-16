import { PageTitle, Panel, Empty } from "@/components/ui/panel";
import { More } from "@/components/ui/table";
import { Receive } from "@/features/wallet/receive";
import { Movements } from "@/features/transactions/movements";
import { Live } from "@/features/kavach/live";
import { config } from "@/config/server";
import { currentSession } from "@/lib/session";
import { load } from "@/services/payment-api";
import { rupees } from "@/lib/money";
import type { Wallet, Movement, Page } from "@/types/payment";
export const metadata = { title: "Receive money" };
export default async function ReceivePage({ searchParams }: PageProps<"/customer/receive">) {
  const { before } = await searchParams;
  const cursor = typeof before === "string" && /^\d+$/.test(before) ? "&before=" + before : "";
  const [wallet, me, incoming] = await Promise.all([
    load<Wallet>("/v1/wallet"),
    currentSession(),
    load<Page<Movement>>("/v1/transactions?kind=transfer&incoming=true&limit=10" + cursor),
  ]);
  return (
    <>
      <PageTitle note={"Available balance · Rs. " + rupees(wallet.balance)}>Receive money</PageTitle>
      {!cursor && <Live seconds={10} controls />}
      <div className="grid items-start gap-6 xl:grid-cols-[4fr_5fr]">
        <Panel>
          <Receive name={me.full_name} id={wallet.pay_id} base={config.publicUrl} />
        </Panel>
        <Panel title="Incoming transfers" flush>
          {incoming.items.length ? <Movements items={incoming.items} /> : <Empty title="No incoming transfers here" />}
          <More href={incoming.next && "?before=" + incoming.next} />
          <p className="px-6 py-4 text-sm text-muted">
            {cursor ? <a href="/customer/receive">Back to newest</a> : "With updates enabled, new transfers appear after the next check."}
          </p>
        </Panel>
      </div>
    </>
  );
}
