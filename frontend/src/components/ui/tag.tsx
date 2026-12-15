const tones = {
  good: "bg-pos-soft text-pos",
  bad: "bg-neg-soft text-neg",
  warn: "bg-warn-soft text-warn",
  quiet: "bg-sunken text-muted",
};
export type Tone = keyof typeof tones;

export function Tag({ tone = "quiet", children }: { tone?: Tone; children: string }) {
  return <span className={`inline-block rounded-sm px-2 py-0.5 text-[13px] font-semibold whitespace-nowrap ${tones[tone]}`}>{children}</span>;
}

const known: Record<string, [Tone, string]> = {
  created: ["warn", "Waiting"],
  completed: ["good", "Paid"],
  cancelled: ["quiet", "Cancelled"],
  expired: ["quiet", "Expired"],
  pending: ["warn", "In review"],
  approved: ["good", "Approved"],
  declined: ["bad", "Declined"],
  suspended: ["bad", "Suspended"],
  active: ["good", "Active"],
  frozen: ["bad", "Frozen"],
};

export function StateTag({ state }: { state: string }) {
  const [tone, name] = known[state] ?? ["quiet", state];
  return <Tag tone={tone}>{name}</Tag>;
}
