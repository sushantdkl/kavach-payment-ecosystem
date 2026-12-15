/** Money is a whole number of paisa everywhere. These two functions are the only conversions. */

const grouped = new Intl.NumberFormat("en-IN");

export function rupees(paisa: number): string {
  const size = Math.abs(paisa);
  const part = String(size % 100).padStart(2, "0");
  return `${paisa < 0 ? "−" : ""}${grouped.format((size - (size % 100)) / 100)}.${part}`;
}

/** "1,250.5" -> 125050. Read as text, so 0.1 + 0.2 can never go wrong. Null: not an amount. */
export function paisa(text: string): number | null {
  const found = /^(\d{1,10})(?:\.(\d{1,2}))?$/.exec(text.trim().replace(/^(?:Rs\.?|NPR)\s*/i, "").replaceAll(",", ""));
  if (!found) return null;
  return Number(found[1]) * 100 + Number((found[2] ?? "").padEnd(2, "0"));
}
