import type { InputHTMLAttributes, ReactNode } from "react";

type Props = InputHTMLAttributes<HTMLInputElement> & { label: string; name: string; error?: string; hint?: string };
const box = "h-12 w-full rounded-md border border-border bg-surface px-4 outline-offset-0 aria-invalid:border-neg";

export function Field({ label, name, error, hint, ...input }: Props) {
  const note = error ?? hint;
  return (
    <div className="grid content-start gap-2">
      <label htmlFor={name} className="text-[13px] font-semibold">
        {label}
      </label>
      <input
        id={name}
        name={name}
        aria-invalid={Boolean(error)}
        aria-describedby={note ? `${name}-note` : undefined}
        className={box}
        {...input}
      />
      {note && (
        <p id={`${name}-note`} role={error ? "alert" : undefined} className={`text-[13px] ${error ? "text-neg" : "text-muted"}`}>
          {note}
        </p>
      )}
    </div>
  );
}

type SelectProps = { label: string; name: string; defaultValue?: string; children: ReactNode; small?: boolean };

export function Select({ label, name, defaultValue, children, small }: SelectProps) {
  return (
    <div className="grid content-start gap-2">
      <label htmlFor={name} className={small ? "sr-only" : "text-[13px] font-semibold"}>
        {label}
      </label>
      <select id={name} name={name} defaultValue={defaultValue} className={small ? "h-9 rounded-md border border-border bg-surface px-2.5 text-[13px]" : box}>
        {children}
      </select>
    </div>
  );
}
