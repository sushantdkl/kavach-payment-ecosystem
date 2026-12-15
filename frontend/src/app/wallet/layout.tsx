import Link from "next/link";
import type { ReactNode } from "react";
import { Brand } from "@/components/brand";
import { currentSession } from "@/lib/session";

export default async function Layout({ children }: { children: ReactNode }) {
  const { full_name } = await currentSession();
  const words = full_name.split(" ");
  const initials = [words[0], words.length > 1 ? words.at(-1) : ""].map((w) => [...(w ?? "")][0]);
  return (
    <div className="mx-auto max-w-[1120px] px-6">
      <header className="flex items-center justify-between py-4">
        <Link href="/wallet" className="rounded-md">
          <Brand />
        </Link>
        <Link href="/wallet/account" className="flex items-center gap-2.5 rounded-md font-semibold">
          <span
            aria-hidden="true"
            className="grid size-9 place-items-center rounded-full bg-ink text-[13px] text-onink uppercase"
          >
            {initials}
          </span>
          <span className="max-w-[40vw] truncate">{full_name}</span>
        </Link>
      </header>
      <main className="py-12">{children}</main>
    </div>
  );
}
