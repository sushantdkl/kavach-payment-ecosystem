"use client";
import { useId, useState } from "react";
import { IconEye, IconEyeOff } from "@tabler/icons-react";
import type { InputHTMLAttributes, ReactNode } from "react";

type Props = InputHTMLAttributes<HTMLInputElement> & { label: string; name: string; error?: string; hint?: string };
const box =
  "h-control w-full rounded-md border border-control bg-surface px-4 outline-offset-0 aria-invalid:border-neg";

export function Field({ label, name, error, hint, ...input }: Props) {
  const id = useId();
  const secret = input.type === "password";
  const [shown, show] = useState(false);
  const note = error ?? hint;
  return (
    <div className="grid content-start gap-2">
      <label htmlFor={id} className="text-[13px] font-semibold">
        {label}
      </label>
      <div className="relative">
        <input
          id={id}
          name={name}
          aria-invalid={Boolean(error)}
          aria-describedby={note ? `${id}-note` : undefined}
          className={box + (secret ? " pr-14" : "")}
          {...input}
          type={secret && shown ? "text" : input.type}
          onBlur={(e) => {
            if (secret && !e.currentTarget.parentElement?.contains(e.relatedTarget)) show(false);
          }}
        />
        {secret && (
          <button
            type="button"
            className="absolute inset-y-0 right-0 grid w-12 place-items-center rounded-md text-muted"
            aria-label={(shown ? "Hide " : "Show ") + label}
            aria-pressed={shown}
            onClick={() => show(!shown)}
            onBlur={() => show(false)}
          >
            {shown ? <IconEyeOff size={20} /> : <IconEye size={20} />}
          </button>
        )}
      </div>
      {note && (
        <p
          id={`${id}-note`}
          role={error ? "alert" : undefined}
          className={`text-[13px] ${error ? "text-neg" : "text-muted"}`}
        >
          {note}
        </p>
      )}
    </div>
  );
}

type SelectProps = { label: string; name: string; defaultValue?: string; children: ReactNode; small?: boolean };

export function Select({ label, name, defaultValue, children, small }: SelectProps) {
  const id = useId();
  return (
    <div className="grid content-start gap-2">
      <label htmlFor={id} className={small ? "sr-only" : "text-[13px] font-semibold"}>
        {label}
      </label>
      <select
        id={id}
        name={name}
        defaultValue={defaultValue}
        className={small ? "h-11 rounded-md border border-control bg-surface px-2.5 text-[13px]" : box}
      >
        {children}
      </select>
    </div>
  );
}
