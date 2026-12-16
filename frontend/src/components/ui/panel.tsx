import type { ReactNode } from "react";

export function Panel({
  title,
  action,
  children,
  flush,
}: {
  title?: string;
  action?: ReactNode;
  children: ReactNode;
  flush?: boolean;
}) {
  return (
    <section className="min-w-0 rounded-lg border border-border bg-surface">
      {(title || action) && (
        <div className="flex flex-wrap items-center justify-between gap-3 px-4 sm:px-6 pt-5">
          {title && <h2>{title}</h2>}
          {action}
        </div>
      )}
      <div className={flush ? "pt-2" : "p-4 sm:p-6"}>{children}</div>
    </section>
  );
}

export function PageTitle({ children, action, note }: { children: ReactNode; action?: ReactNode; note?: ReactNode }) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="break-words">{children}</h1>
        {note && <p className="mt-2 max-w-[65ch] text-muted">{note}</p>}
      </div>
      {action && <div className="flex flex-wrap gap-3">{action}</div>}
    </div>
  );
}

/** Says plainly that there is nothing yet, and what would put something here. */
export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="px-6 py-12 text-center">
      <p className="font-semibold">{title}</p>
      {children && <div className="mx-auto mt-1 max-w-[46ch] text-muted">{children}</div>}
    </div>
  );
}

export function Notice({
  tone = "quiet",
  children,
}: {
  tone?: "quiet" | "bad" | "good" | "warn";
  children: ReactNode;
}) {
  const tones = {
    quiet: "bg-sunken",
    bad: "bg-neg-soft text-neg",
    good: "bg-pos-soft text-pos",
    warn: "bg-warn-soft text-warn",
  };
  return (
    <div role={tone === "bad" ? "alert" : "status"} className={`rounded-md px-4 py-3 ${tones[tone]}`}>
      {children}
    </div>
  );
}

export function Details({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl>
      {rows.map(([name, value]) => (
        <div
          key={name}
          className="flex flex-wrap justify-between gap-x-4 gap-y-1 border-b border-border py-3.5 last:border-0"
        >
          <dt className="text-muted">{name}</dt>
          <dd className="min-w-0 ml-auto text-right font-semibold break-words">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Figures({ items }: { items: { label: string; value: ReactNode; note?: ReactNode }[] }) {
  return (
    <dl
      className={`grid sm:grid-cols-2 gap-px overflow-hidden rounded-lg border border-border bg-border ${items.length > 2 ? "lg:grid-cols-4" : ""}`}
    >
      {items.map(({ label, value, note }) => (
        <div key={label} className="min-w-0 bg-surface p-5">
          <dt className="text-[13px] text-muted">{label}</dt>
          <dd className="mt-1 text-[22px] leading-7 font-semibold break-words tabular-nums">{value}</dd>
          {note && <dd className="mt-1 text-[13px] text-muted">{note}</dd>}
        </div>
      ))}
    </dl>
  );
}
