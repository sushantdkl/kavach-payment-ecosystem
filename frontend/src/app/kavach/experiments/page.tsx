import type { Metadata } from "next";
import { Empty, Notice, PageTitle, Panel } from "@/components/ui/panel";
import { Filters, Table } from "@/components/ui/table";
import { Tag } from "@/components/ui/tag";
import { nameOf } from "@/features/kavach/parts";
import { count, figure, onDayAtTime, words } from "@/lib/format";
import { see } from "@/services/kavach-api";
import type { Run } from "@/types/kavach";

export const metadata: Metadata = { title: "Experiments" };

const purposes: [string, string][] = [
  ["", "All"],
  ["comparison", "Comparison"],
  ["collection", "Training data"],
  ["capacity", "Capacity"],
];

export default async function ExperimentsPage({ searchParams }: PageProps<"/kavach/experiments">) {
  const { purpose: wanted } = await searchParams;
  const purpose = purposes.some(([p]) => p === wanted) ? String(wanted) : "";
  const found = await see<Run[]>("/v1/runs?limit=200");
  const rows = found.ok
    ? found.data.filter((r) => !purpose || r.purpose === purpose).flatMap((run) => (run.result && Object.keys(run.result).length ? Object.entries(run.result) : [["", null] as const]).map(([service, result]) => ({ run, service, result })))
    : [];
  return (
    <>
      <PageTitle note="Scripted customers send planned workloads to the real services. The plan is fixed before a run starts. Everything in this table was measured. Runs that failed stay listed.">Experiments</PageTitle>
      {!found.ok ? (
        <Notice tone="warn">{found.message}</Notice>
      ) : (
        <Panel flush action={<Filters label="Purpose" options={purposes} current={purpose} href={(p) => (p ? `?purpose=${p}` : "?")} />}>
          {rows.length ? (
            <Table
              label="Runs"
              rows={rows}
              id={({ run, service }) => run.id + service}
              columns={[
                {
                  name: "Run",
                  cell: ({ run }) => (
                    <>
                      <span className="font-semibold">{words(run.family)}</span>
                      <span className="block font-mono text-[12px] text-muted">{run.name}</span>
                    </>
                  ),
                },
                { name: "Scaling", cell: ({ run }) => <span className="whitespace-nowrap">{run.strategy}</span> },
                { name: "Service", cell: ({ service }) => (service ? nameOf(service) : "–") },
                { name: "Started", cell: ({ run }) => <span className="whitespace-nowrap">{onDayAtTime(run.started_at)}</span> },
                {
                  name: "State",
                  cell: ({ run }) => (
                    <span title={run.reason ?? undefined}>
                      <Tag tone={run.finished_at === null ? "warn" : run.valid ? "good" : "bad"}>{run.finished_at === null ? "Running" : run.valid ? "Valid" : "Not valid"}</Tag>
                    </span>
                  ),
                },
                { name: "Requests", right: true, cell: ({ result }) => (result ? count(result.requests) : "–") },
                { name: "P95, ms", right: true, cell: ({ result }) => figure(result?.p95_ms) },
                { name: "Windows missed", right: true, cell: ({ result }) => (result ? `${result.windows_failed} of ${result.windows}` : "–") },
                { name: "Pod seconds", right: true, cell: ({ result }) => figure(result?.pod_seconds && Math.round(result.pod_seconds)) },
              ]}
            />
          ) : (
            <Empty title="No runs yet" />
          )}
        </Panel>
      )}
    </>
  );
}
