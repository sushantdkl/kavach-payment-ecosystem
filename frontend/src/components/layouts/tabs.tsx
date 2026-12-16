"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import {
  IconWallet,
  IconArrowUpRight,
  IconArrowDownLeft,
  IconScan,
  IconPlus,
  IconReceipt,
  IconShieldLock,
  IconChartBar,
  IconBuildingStore,
  IconCode,
  IconUsers,
  IconQrcode,
  IconListDetails,
  IconActivity,
  IconCpu,
  IconAdjustments,
  IconChartLine,
  IconHistory,
  IconLayoutDashboard,
} from "@tabler/icons-react";
const icons = {
  customer: [IconWallet, IconArrowUpRight, IconArrowDownLeft, IconScan, IconPlus, IconReceipt, IconShieldLock],
  merchant: [IconBuildingStore, IconPlus, IconReceipt, IconQrcode, IconChartBar, IconCode],
  admin: [IconLayoutDashboard, IconUsers, IconBuildingStore, IconReceipt, IconListDetails, IconChartBar, IconHistory],
  kavach: [IconActivity, IconShieldLock, IconReceipt, IconCpu, IconAdjustments, IconChartLine, IconHistory],
};
export function Tabs({ items }: { items: [string, string][] }) {
  const path = usePathname();
  const area = items[0]?.[0].slice(1) as keyof typeof icons;
  const active = items
    .map(([url]) => url)
    .filter((url) => path === url || path.startsWith(url + "/"))
    .at(-1);
  return (
    <nav
      aria-label="Pages"
      className="no-print flex flex-wrap gap-1 border-b border-border py-2 lg:flex-col lg:self-start lg:border-0 lg:py-0"
    >
      {items.map(([href, label], i) => {
        const Icon = icons[area][i] ?? IconLayoutDashboard;
        return (
          <Link
            key={href}
            href={href}
            aria-current={href === active ? "page" : undefined}
            className="flex min-h-11 items-center gap-3 rounded-md px-2 text-[13px] font-medium text-muted hover:bg-sunken aria-[current]:bg-ink aria-[current]:text-white sm:px-3 lg:min-h-12 lg:text-[15px]"
          >
            <Icon className="hidden sm:block" size={19} aria-hidden />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}

/** The parts of the platform that this person may open. */
export function Portals({ items }: { items: [string, string][] }) {
  const path = usePathname();
  return (
    <nav aria-label="Areas" className="no-print order-last flex w-full flex-wrap gap-1 sm:order-none sm:w-auto">
      {items.map(([href, name]) => (
        <Link
          key={href}
          href={href}
          aria-current={path.startsWith(href) ? "true" : undefined}
          className="flex min-h-11 items-center rounded-md px-2 py-2 text-[13px] font-semibold text-muted hover:text-text aria-[current]:bg-sunken aria-[current]:text-text"
        >
          {name}
        </Link>
      ))}
    </nav>
  );
}
