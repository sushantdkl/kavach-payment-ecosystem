import { rupees } from "./money";

const zone = { timeZone: "Asia/Kathmandu" } as const;
const day = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", ...zone });
const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", ...zone });
const exact = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit", ...zone });
const whole = new Intl.NumberFormat("en-IN");

export const onDay = (iso: string) => day.format(new Date(iso));
export const atTime = (iso: string) => time.format(new Date(iso));
export const atSecond = (iso: string) => exact.format(new Date(iso));
export const onDayAtTime = (iso: string) => `${onDay(iso)}, ${atTime(iso)}`;
export const count = (n: number) => whole.format(n);

/** Three figures that matter: 0.123, 12.3, 1,235. */
export function figure(n: number | null | undefined, unit = ""): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "–";
  const size = Math.abs(n);
  const text = size >= 100 || Number.isInteger(n) ? whole.format(Math.round(n)) : n.toFixed(size >= 10 ? 1 : 2);
  return unit ? `${text} ${unit}` : text;
}

/** "see_kavach" -> "See kavach" */
export function words(code: string): string {
  const text = code.replaceAll("_", " ").replaceAll("-", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** A short name for a browser's long description of itself. */
export function browser(agent: string): string {
  const name = /Edg\//.test(agent) ? "Edge" : /Firefox\//.test(agent) ? "Firefox" : /Chrome\//.test(agent) ? "Chrome" : /Safari\//.test(agent) ? "Safari" : "Unknown browser";
  const system = /Windows/.test(agent) ? "Windows" : /Android/.test(agent) ? "Android" : /iPhone|iPad/.test(agent) ? "iOS" : /Mac OS/.test(agent) ? "macOS" : /Linux/.test(agent) ? "Linux" : "";
  return system ? `${name} on ${system}` : name;
}

/** Details of a recorded action as plain text. Amounts are stored in paisa. */
export const details = (d: Record<string, unknown>): string =>
  Object.entries(d)
    .map(([name, v]) => `${words(name)}: ${name === "amount" && typeof v === "number" ? `Rs. ${rupees(v)}` : typeof v === "object" ? JSON.stringify(v) : v}`)
    .join(", ") || "–";
