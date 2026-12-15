"use client";

import type { ReactNode } from "react";
import { useFormStatus } from "react-dom";

const looks = {
  primary: "bg-ink text-onink hover:bg-ink/85",
  quiet: "bg-surface border border-border hover:bg-sunken",
  danger: "bg-neg-soft text-neg hover:bg-neg-soft/70",
};

type Props = { children: ReactNode; look?: keyof typeof looks; wide?: boolean };

export function Button({ children, look = "primary", wide }: Props) {
  const { pending } = useFormStatus();
  return (
    <button
      disabled={pending}
      aria-busy={pending}
      className={`h-12 cursor-pointer rounded-md px-6 font-semibold transition-colors disabled:cursor-default disabled:opacity-60 ${looks[look]} ${wide ? "w-full" : ""}`}
    >
      {children}
    </button>
  );
}
