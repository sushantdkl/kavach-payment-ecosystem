import Link from "next/link";
import {
  IconArrowUpRight,
  IconArrowDownLeft,
  IconScan,
  IconBuildingStore,
  IconChevronRight,
} from "@tabler/icons-react";
import { Empty, Panel } from "@/components/ui/panel";
import { TextLink } from "@/components/ui/table";
import { Movements } from "@/features/transactions/movements";
import { Balance } from "@/features/wallet/balance";
import { currentSession } from "@/lib/session";
import { load } from "@/services/payment-api";
import type { Movement, Page, Wallet } from "@/types/payment";

export const metadata = { title: "Wallet" };
const actions = [
  { path: "send", label: "Send money", Icon: IconArrowUpRight },
  { path: "receive", label: "Receive money", Icon: IconArrowDownLeft },
  { path: "pay", label: "Scan & pay", Icon: IconScan },
  { path: "pay#manual", label: "Pay a shop", Icon: IconBuildingStore },
];
export default async function HomePage() {
  const [wallet, recent, me, security] = await Promise.all([
    load<Wallet>("/v1/wallet"),
    load<Page<Movement>>("/v1/transactions?limit=6"),
    currentSession(),
    load<{ pin: boolean }>("/v1/auth/security"),
  ]);
  return (
    <>
      <p className="eyebrow">Personal wallet · Sandbox</p>
      <h1 className="mb-6 mt-1">{me.full_name}</h1>
      <div className="grid items-start gap-6 xl:grid-cols-[5fr_6fr]">
        <div className="grid min-w-0 gap-5">
          <Balance amount={wallet.balance} />
          {!security.pin && (
            <Link
              href="/customer/security"
              className="flex items-center justify-between gap-3 rounded-md bg-warn-soft p-4 font-medium text-warn"
            >
              Set up your MPIN to send money and pay shops <IconChevronRight size={18} />
            </Link>
          )}
          <nav
            aria-label="Wallet actions"
            className="grid grid-cols-2 overflow-hidden rounded-lg border border-border bg-surface"
          >
            {actions.map(({ path, label, Icon }) => (
              <Link
                key={path}
                href={"/customer/" + path}
                className="flex min-h-24 flex-col items-start gap-3 p-5 font-semibold odd:border-r border-border hover:bg-bg [&:nth-child(-n+2)]:border-b"
              >
                <Icon size={24} className="text-accent" />
                {label}
              </Link>
            ))}
          </nav>
        </div>
        <Panel title="Recent activity" action={<TextLink href="/customer/history">See all</TextLink>} flush>
          {recent.items.length ? (
            <Movements items={recent.items} />
          ) : (
            <Empty title="No activity yet">Add sandbox money to start sending and paying.</Empty>
          )}
        </Panel>
      </div>
    </>
  );
}
