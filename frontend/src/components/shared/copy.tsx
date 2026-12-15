"use client";

import { useState } from "react";

export function Copy({ text, label = "Copy" }: { text: string; label?: string }) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      onClick={async () => {
        await navigator.clipboard.writeText(text);
        setDone(true);
        setTimeout(() => setDone(false), 2000);
      }}
      className="h-9 shrink-0 cursor-pointer rounded-md border border-border bg-surface px-3.5 text-[13px] font-semibold hover:bg-sunken"
    >
      <span aria-live="polite">{done ? "Copied" : label}</span>
    </button>
  );
}

export function Print() {
  return (
    <button
      type="button"
      onClick={() => window.print()}
      className="no-print h-9 cursor-pointer rounded-md border border-border bg-surface px-3.5 text-[13px] font-semibold hover:bg-sunken"
    >
      Print or save as PDF
    </button>
  );
}
