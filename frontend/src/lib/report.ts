export const periods: [string, string][] = [
  ["7", "7 days"],
  ["30", "30 days"],
  ["90", "90 days"],
  ["366", "1 year"],
];

export function readDays(wanted: unknown): number {
  return periods.some(([days]) => days === wanted) ? Number(wanted) : 30;
}

/** A leading quote stops a spreadsheet from running a cell that starts like a formula. */
function cell(value: unknown): string {
  const text = String(value ?? "");
  const safe = typeof value === "string" && /^[=+\-@\t\r]/.test(text) ? `'${text}` : text;
  return /[",\r\n]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
}

export function csv(rows: object[]): string {
  const names = Object.keys(rows[0] ?? {});
  return [names, ...rows.map((r) => names.map((n) => (r as Record<string, unknown>)[n]))].map((r) => r.map(cell).join(",")).join("\r\n") + "\r\n";
}

export function download(text: string, name: string): Response {
  return new Response(text, {
    headers: { "Content-Type": "text/csv; charset=utf-8", "Content-Disposition": `attachment; filename="${name}"`, "Cache-Control": "no-store" },
  });
}
