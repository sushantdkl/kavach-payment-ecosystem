import Link from "next/link";
import type { ReactNode } from "react";

export type Column<T> = { name: string; cell: (row: T) => ReactNode; right?: boolean };

/** A real table, so it can be read row by row with a screen reader. Wide ones scroll sideways. */
export function Table<T>({
  label,
  columns,
  rows,
  id,
}: {
  label: string;
  columns: Column<T>[];
  rows: T[];
  id: (row: T) => string | number;
}) {
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={label}>
      <table className="w-full text-left">
        <thead>
          <tr className="border-b border-border text-[13px] text-muted">
            {columns.map((c) => (
              <th
                key={c.name}
                scope="col"
                className={`px-3 py-3 font-medium whitespace-nowrap bg-bg first:pl-6 last:pr-6 ${c.right ? "text-right" : ""}`}
              >
                {c.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={id(row)} className="border-b border-border last:border-0">
              {columns.map((c) => (
                <td
                  key={c.name}
                  className={`px-3 py-3.5 align-top first:pl-6 last:pr-6 ${c.right ? "text-right whitespace-nowrap tabular-nums" : ""}`}
                >
                  {c.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function TextLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link href={href} className="font-semibold underline decoration-border underline-offset-4 hover:decoration-text">
      {children}
    </Link>
  );
}

/** Filters are links, so a filtered page can be shared and the back button works. */
export function Filters({
  label,
  options,
  current,
  href,
}: {
  label: string;
  options: [string, string][];
  current: string;
  href: (value: string) => string;
}) {
  return (
    <nav aria-label={label} className="flex flex-wrap gap-1">
      {options.map(([value, name]) => (
        <Link
          key={value}
          href={href(value)}
          aria-current={value === current ? "true" : undefined}
          className="inline-flex min-h-11 items-center rounded-md px-3 py-2 text-[13px] font-semibold text-muted hover:text-text aria-[current]:bg-sunken aria-[current]:text-text"
        >
          {name}
        </Link>
      ))}
    </nav>
  );
}

export function More({ href }: { href: string | null }) {
  if (!href) return null;
  return (
    <div className="border-t border-border px-6 py-4">
      <TextLink href={href}>Show older</TextLink>
    </div>
  );
}
