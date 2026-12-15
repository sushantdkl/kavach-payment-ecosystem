import type { InputHTMLAttributes } from "react";

type Props = InputHTMLAttributes<HTMLInputElement> & { label: string; name: string; error?: string };

export function Field({ label, name, error, ...input }: Props) {
  return (
    <div className="grid gap-2">
      <label htmlFor={name} className="text-[13px] font-semibold">
        {label}
      </label>
      <input
        id={name}
        name={name}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${name}-error` : undefined}
        className="h-12 w-full rounded-md border border-border bg-surface px-4 outline-offset-0 aria-invalid:border-neg"
        {...input}
      />
      {error && (
        <p id={`${name}-error`} role="alert" className="text-[13px] text-neg">
          {error}
        </p>
      )}
    </div>
  );
}
