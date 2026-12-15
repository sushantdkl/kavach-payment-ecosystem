"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export function Tabs({ items }: { items: [string, string][] }) {
  const path = usePathname();
  const current = items
    .map(([href]) => href)
    .filter((href) => path === href || path.startsWith(`${href}/`))
    .sort((a, b) => b.length - a.length)[0];
  return (
    <nav aria-label="Pages" className="no-print -mx-6 overflow-x-auto border-b border-border px-6">
      <ul className="flex gap-6">
        {items.map(([href, name]) => (
          <li key={href}>
            <Link
              href={href}
              aria-current={href === current ? "page" : undefined}
              className="-mb-px block border-b-2 border-transparent py-3 font-semibold whitespace-nowrap text-muted hover:text-text aria-[current]:border-ink aria-[current]:text-text"
            >
              {name}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

/** The parts of the platform that this person may open. */
export function Portals({ items }: { items: [string, string][] }) {
  const path = usePathname();
  return (
    <nav aria-label="Areas" className="no-print order-last flex w-full gap-1 sm:order-none sm:w-auto">
      {items.map(([href, name]) => (
        <Link
          key={href}
          href={href}
          aria-current={path.startsWith(href) ? "true" : undefined}
          className="rounded-md px-3 py-2 text-[13px] font-semibold text-muted hover:text-text aria-[current]:bg-sunken aria-[current]:text-text"
        >
          {name}
        </Link>
      ))}
    </nav>
  );
}
