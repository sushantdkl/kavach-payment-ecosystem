"use client";
import { useState } from "react";
import Link from "next/link";
import { IconEye, IconEyeOff, IconPlus, IconQrcode } from "@tabler/icons-react";
import { rupees } from "@/lib/money";

export function Balance({ amount }: { amount: number }) {
  const [hidden, hide] = useState(false);
  return (
    <section className="relative isolate overflow-hidden rounded-lg bg-ink p-6 text-white sm:p-8">
      <div
        aria-hidden
        className="absolute inset-y-0 right-0 -z-10 w-3/5 bg-[url(/lattice.svg)] bg-[length:650px] bg-right-top [mask-image:linear-gradient(to_right,transparent,black)]"
      />
      <div className="flex items-center gap-2 text-white/85">
        Available balance
        <button
          className="grid size-11 place-items-center rounded-md hover:bg-white/10"
          aria-label={hidden ? "Show balance" : "Hide balance"}
          onClick={() => hide(!hidden)}
        >
          {hidden ? <IconEyeOff size={20} /> : <IconEye size={20} />}
        </button>
      </div>
      <p className="text-[clamp(26px,3.25vw,40px)] leading-tight font-semibold tracking-tight">
        {hidden ? "Rs. ••••••" : "Rs. " + rupees(amount)}
      </p>
      <div className="mt-10 flex flex-wrap gap-3 text-sm font-semibold">
        <Link
          href="/customer/add"
          className="flex min-h-11 items-center gap-2 rounded-md bg-lime px-3 text-ink hover:bg-white"
        >
          <IconPlus size={17} />
          Add money
        </Link>
        <Link
          href="/customer/receive"
          className="flex min-h-11 items-center gap-2 rounded-md border border-white/50 px-3 hover:bg-white/10"
        >
          <IconQrcode size={18} />
          My QR
        </Link>
      </div>
    </section>
  );
}
