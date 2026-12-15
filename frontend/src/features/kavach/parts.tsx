import { Table } from "@/components/ui/table";
import { Tag, type Tone } from "@/components/ui/tag";
import { atSecond, figure, onDay, words } from "@/lib/format";
import type { Decision, Mode } from "@/types/kavach";

export const serviceName: Record<string, string> = { "backend-auth": "Sign-in service", "backend-payments": "Payment service" };
export const nameOf = (service: string) => serviceName[service] ?? service;

const modes: Record<Mode, Tone> = { off: "quiet", shadow: "warn", active: "good" };
export const ModeTag = ({ mode }: { mode: Mode }) => <Tag tone={modes[mode]}>{words(mode)}</Tag>;

const results: Record<string, [Tone, string]> = {
  applied: ["good", "Done"],
  not_applied: ["quiet", "Shadow only"],
  not_needed: ["quiet", "No change"],
  failed: ["bad", "Failed"],
};

export function Decisions({ items }: { items: Decision[] }) {
  return (
    <Table
      label="Decisions"
      rows={items}
      id={(d) => d.id}
      columns={[
        {
          name: "When",
          cell: (d) => (
            <span className="whitespace-nowrap tabular-nums">
              {onDay(d.at)}, {atSecond(d.at)}
            </span>
          ),
        },
        { name: "Action", cell: (d) => <span className="font-semibold">{words(d.action)}</span> },
        { name: "Why", cell: (d) => <span className="text-[13px]">{d.reasons.map(words).join(", ")}</span> },
        { name: "Demand", right: true, cell: (d) => figure(d.demand) },
        { name: "Forecast", right: true, cell: (d) => figure(d.forecast) },
        { name: "Headroom", right: true, cell: (d) => `${(d.headroom * 100).toFixed(0)}%` },
        { name: "Pods", right: true, cell: (d) => (d.replicas === d.wanted ? d.wanted : `${d.wanted} → ${d.replicas}`) },
        {
          name: "Result",
          cell: (d) => {
            const [tone, name] = results[d.result] ?? ["quiet", d.result];
            return <Tag tone={tone}>{d.outcome ? `${name}, ${d.outcome.replaceAll("_", " ")}` : name}</Tag>;
          },
        },
      ]}
    />
  );
}
