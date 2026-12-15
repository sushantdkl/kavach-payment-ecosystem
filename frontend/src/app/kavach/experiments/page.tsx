import type { Metadata } from "next";
import { ButtonLink } from "@/components/ui/button";
import { Empty, Notice, PageTitle, Panel } from "@/components/ui/panel";
import { Filters, Table } from "@/components/ui/table";
import { Tag } from "@/components/ui/tag";
import { standings } from "@/features/kavach/compare";
import { nameOf } from "@/features/kavach/parts";
import { purposes, readPurpose } from "@/features/kavach/purposes";
import { count, figure, onDayAtTime, words } from "@/lib/format";
import { see } from "@/services/kavach-api";
import type { Run } from "@/types/kavach";

export const metadata: Metadata = { title: "Experiments" };

export default async function ExperimentsPage({ searchParams }: PageProps<"/kavach/experiments">) {
  const { purpose: wanted } = await searchParams;
  const purpose = readPurpose(wanted);
  const [found, compared] = await Promise.all([see<Run[]>(`/v1/runs?limit=200${purpose && `&purpose=${purpose}`}`), see<Run[]>("/v1/runs?limit=1000&purpose=comparison")]);
  const strategies = compared.ok ? standings(compared.data) : [];
  const rows = found.ok
    ? found.data.flatMap((run) => (run.result && Object.keys(run.result).length ? Object.entries(run.result) : [["", null] as const]).map(([service, result]) => ({ run, service, result })))
    : [];
  return (
    <>
      <PageTitle
        action={
          <ButtonLink href={`/kavach/experiments/export${purpose && `?purpose=${purpose}`}`} look="quiet" size="small" file>
            Download CSV
          </ButtonLink>
        }
        note="Scripted customers send planned workloads to the real services. The plan is fixed before a run starts. Everything in this table was measured. Runs that failed stay listed.">Experiments</PageTitle>
      {!found.ok ? (
        <Notice tone="warn">{found.message}</Notice>
      ) : (
        <div className="grid gap-6">
        <Panel title="Ways of scaling compared" flush>
          {strategies.length ? (
            <Table
              label="Ways of scaling compared"
              rows={strategies}
              id={(s) => s.service + s.strategy}
              columns={[
                { name: "Service", cell: (s) => nameOf(s.service) },
                { name: "Scaling", cell: (s) => <span className="font-semibold whitespace-nowrap">{s.strategy}</span> },
                { name: "Equal plans", right: true, cell: (s) => s.plans },
                { name: "Windows missed", right: true, cell: (s) => `${(s.failed * 100).toFixed(1)}%` },
                { name: "P95, ms", right: true, cell: (s) => figure(s.p95) },
                { name: "P99, ms", right: true, cell: (s) => figure(s.p99) },
                { name: "Pod seconds", right: true, cell: (s) => figure(s.podSeconds) },
              ]}
            />
          ) : (
            <Empty title="Not compared yet">Averages appear when every way of scaling has met the same demand.</Empty>
          )}
        </Panel>
        <Panel title="Runs" flush action={<Filters label="Purpose" options={purposes} current={purpose} href={(p) => (p ? `?purpose=${p}` : "?")} />}>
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
        </div>
      )}
    </>
  );
}
