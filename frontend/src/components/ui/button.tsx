"use client";

import Link from "next/link";
import { useRef, useState, useId, type ComponentProps, type ReactNode } from "react";
import { useFormStatus } from "react-dom";

const looks = {
  primary: "bg-ink text-onink hover:bg-ink/85",
  quiet: "bg-surface border border-border hover:bg-sunken",
  danger: "bg-neg-soft text-neg hover:bg-neg-soft/70",
};
const sizes = { normal: "min-h-control py-2 px-5", small: "min-h-11 px-3.5 text-[13px]" };

type Style = { look?: keyof typeof looks; size?: keyof typeof sizes; wide?: boolean };

const style = ({ look = "primary", size = "normal", wide }: Style) =>
  `inline-flex max-w-full gap-2 cursor-pointer items-center justify-center rounded-md font-semibold text-center transition-[background-color,transform] duration-150 active:scale-[0.98] disabled:cursor-default disabled:opacity-60 ${looks[look]} ${sizes[size]} ${wide ? "w-full" : ""}`;

type Props = Style & Omit<ComponentProps<"button">, "className"> & { children: ReactNode; confirm?: string };

/** Waits while its form is being sent, so nothing is sent twice. */
export function Button({ children, look, size, wide, disabled, confirm, ...rest }: Props) {
  const { pending } = useFormStatus();
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const [detail, setDetail] = useState("");
  const id = useId();
  const question = confirm ?? (look === "danger" ? String(children) + "?" : undefined);
  return (
    <>
      <button
        {...rest}
        ref={trigger}
        onClick={(e) => {
          rest.onClick?.(e);
          if (!question || e.defaultPrevented) return;
          e.preventDefault();
          const form = e.currentTarget.form;
          if (!form?.reportValidity()) return;
          const data = new FormData(form);
          setDetail(
            [data.get("amount") && "Rs. " + data.get("amount"), data.get("reference"), data.get("role")]
              .filter(Boolean)
              .join(" · "),
          );
          dialog.current?.showModal();
        }}
        disabled={pending || disabled}
        aria-busy={pending}
        className={style({ look, size, wide })}
      >
        {pending ? <span role="status">Working…</span> : children}
      </button>
      {question && (
        <dialog
          ref={dialog}
          aria-labelledby={id}
          className="m-auto w-[min(90vw,400px)] rounded-lg bg-white p-6 text-left text-text shadow-dialog backdrop:bg-ink/45"
        >
          <h2 id={id}>{question}</h2>
          {detail && <p className="mt-3 whitespace-normal text-muted">{detail}</p>}
          <div className="mt-6 flex flex-wrap gap-3">
            <button type="button" className={style({ look: "quiet" })} onClick={() => dialog.current?.close()}>
              Go back
            </button>
            <button
              type="button"
              className={style({ look: "primary" })}
              onClick={() => {
                dialog.current?.close();
                const button = trigger.current;
                if (button && !button.disabled) button.form?.requestSubmit(button);
              }}
            >
              Confirm
            </button>
          </div>
        </dialog>
      )}
    </>
  );
}

export function ButtonLink({
  href,
  children,
  look,
  size,
  wide,
  file,
}: Style & { href: string; children: ReactNode; file?: boolean }) {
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
