import Link from "next/link";
import type { ReactNode } from "react";
import { Brand } from "@/components/ui/brand";
import { currentSession } from "@/lib/session";
import { Portals, Tabs } from "./tabs";

export async function Shell({ tabs, children }: { tabs: [string, string][]; children: ReactNode }) {
  const { full_name, permissions } = await currentSession();
  const words = full_name.split(" ");
  const initials = [words[0], words.length > 1 ? words.at(-1) : ""].map((w) => [...(w ?? "")][0]);
  const portals: [string, string][] = [
    ["/customer", "Personal"],
    ["/merchant", "Business"],
  ];
  if (permissions.includes("see")) portals.push(["/admin", "Administration"]);
  if (permissions.includes("see_kavach")) portals.push(["/kavach", "Kavach AI"]);
  return (
    <div className={tabs[0]?.[0] === "/kavach" ? "ops" : ""}>
      <a className="sr-only focus:not-sr-only focus:bg-white focus:p-4" href="#content">
        Skip to content
      </a>
      <div className="border-b border-border bg-surface">
        <div className="mx-auto max-w-[1380px] px-4 sm:px-8">
          <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-3">
            <Link href="/" className="rounded-md">
              <Brand />
            </Link>
            <Portals items={portals} />
            <Link href="/customer/security" className="no-print flex items-center gap-2.5 rounded-md font-semibold">
              <span
                aria-hidden="true"
                className="grid size-9 place-items-center rounded-full bg-ink text-[13px] text-onink uppercase"
              >
                {initials}
              </span>
              <span className="max-w-[22vw] truncate sm:max-w-[180px]">{full_name}</span>
            </Link>
          </header>
        </div>
      </div>
      <div className="mx-auto grid max-w-[1380px] gap-5 px-4 pb-12 sm:px-8 lg:grid-cols-[212px_minmax(0,1fr)] lg:gap-8 lg:pt-9">
        <Tabs items={tabs} />
        <main id="content" className="min-w-0">
          {children}
        </main>
      </div>
    </div>
  );
}
