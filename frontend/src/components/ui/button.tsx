"use client";

import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";
import { useFormStatus } from "react-dom";

const looks = {
  primary: "bg-ink text-onink hover:bg-ink/85",
  quiet: "bg-surface border border-border hover:bg-sunken",
  danger: "bg-neg-soft text-neg hover:bg-neg-soft/70",
};
const sizes = { normal: "h-12 px-6", small: "h-9 px-3.5 text-[13px]" };

type Style = { look?: keyof typeof looks; size?: keyof typeof sizes; wide?: boolean };

const style = ({ look = "primary", size = "normal", wide }: Style) =>
  `inline-flex shrink-0 cursor-pointer items-center justify-center rounded-md font-semibold whitespace-nowrap transition-[background-color,transform] duration-150 active:scale-[0.98] disabled:cursor-default disabled:opacity-60 ${looks[look]} ${sizes[size]} ${wide ? "w-full" : ""}`;

type Props = Style & Omit<ComponentProps<"button">, "className"> & { children: ReactNode };

/** Waits while its form is being sent, so nothing is sent twice. */
export function Button({ children, look, size, wide, disabled, ...rest }: Props) {
  const { pending } = useFormStatus();
  return (
    <button {...rest} disabled={pending || disabled} aria-busy={pending} className={style({ look, size, wide })}>
      {children}
    </button>
  );
}

export function ButtonLink({ href, children, look, size, wide, file }: Style & { href: string; children: ReactNode; file?: boolean }) {
  // A download is not a page, so the router must not open it or load it in advance.
  if (file) {
    return (
      <a href={href} download className={style({ look, size, wide })}>
        {children}
      </a>
    );
  }
  return (
    <Link href={href} className={style({ look, size, wide })}>
      {children}
    </Link>
  );
}
