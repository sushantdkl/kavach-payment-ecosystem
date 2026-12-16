import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Empty, Figures, Notice, PageTitle, Panel } from "@/components/ui/panel";
import { Filters } from "@/components/ui/table";
import { Chart } from "@/features/kavach/chart";
import { FixForm, SettingsForm } from "@/features/kavach/forms";
import { Live } from "@/features/kavach/live";
import { Decisions, ModeTag, nameOf, serviceName } from "@/features/kavach/parts";
import { atTime, figure } from "@/lib/format";
import { currentSession } from "@/lib/session";
import { see } from "@/services/kavach-api";
import type { Decision, Forecasts, Service, Telemetry } from "@/types/kavach";

export const metadata: Metadata = { title: "Kavach AI" };

const spans: [string, string][] = [
  ["15", "15 minutes"],
  ["60", "1 hour"],
  ["360", "6 hours"],
  ["1440", "1 day"],
];

export default async function ServicePage({ params, searchParams }: PageProps<"/kavach/services/[service]">) {
  const [{ service: name }, { minutes: wanted }, me] = await Promise.all([params, searchParams, currentSession()]);
  if (!(name in serviceName)) notFound();
  const minutes = spans.some(([m]) => m === wanted) ? String(wanted) : "15";
  const base = `/v1/services/${name}`;
  const [services, telemetry, forecasts, changes] = await Promise.all([
    see<Service[]>("/v1/services"),
    see<Telemetry>(`${base}/telemetry?minutes=${minutes}`),
    see<Forecasts>(`${base}/forecasts?minutes=${minutes}`),
    see<Decision[]>(`${base}/decisions?changes=true&limit=10`),
  ]);
  if (!services.ok || !telemetry.ok || !forecasts.ok || !changes.ok) {
    const bad = [services, telemetry, forecasts, changes].find((a) => !a.ok);
    return (
      <>
        <PageTitle>{nameOf(name)}</PageTitle>
        <Notice tone="warn">{bad && !bad.ok ? bad.message : ""}</Notice>
      </>
    );
  }
  const s = services.data.find((each) => each.name === name);
  if (!s) notFound();
  const points = telemetry.data.points;
  const times = points.map((p) => p.at);
  const predicted = new Map(forecasts.data.points.map((f) => [f.at, f.predicted]));
  const pick = <K extends keyof (typeof points)[number]>(key: K) => points.map((p) => p[key]);
  const accuracy = forecasts.data.accuracy;
  const planned = { name: "Planned workload", values: points.map((p) => p.run_id !== null) };
  return (
    <>
      <PageTitle
        action={<Filters label="Period" options={spans} current={minutes} href={(m) => `?minutes=${m}`} />}
        note={<ModeTag mode={s.mode} />}
      >
        {nameOf(name)}
      </PageTitle>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 text-sm text-muted">
        <span>
          {telemetry.data.step_seconds} s chart intervals · Nepal time ·{" "}
          {s.latest ? "Latest sample " + atTime(s.latest.ended_at) : "Awaiting measurements"}
        </span>
        <Live controls seconds={Number(minutes) > 60 ? 30 : 5} />
      </div>
      <div className="grid gap-6">
        {s.manual !== null && s.manual_until && (
          <Notice tone="warn">
            The number of pods is fixed at {s.manual} until {atTime(s.manual_until)}.
          </Notice>
        )}
        <Figures
          items={[
            { label: "Demand now", value: figure(s.latest?.load), note: "standard requests/s" },
            {
              label: "Pods ready",
              value: s.latest ? `${s.latest.ready} of ${s.latest.wanted}` : "–",
              note: `between ${s.smallest} and ${s.largest}`,
            },
            {
              label: "One pod can serve",
              value: figure(s.capacity),
              note: s.capacity === null ? "not measured yet" : "standard requests/s",
            },
            {
              label: "Forecast error, last hour",
              value: figure(accuracy?.mae),
              note: accuracy
                ? `${figure(accuracy.last_value_mae)} if demand stayed the same`
                : "no matched forecast yet",
            },
          ]}
        />
        {points.length > 1 ? (
          <Panel>
            <div className="grid gap-x-10 gap-y-9 lg:grid-cols-2">
              <Chart
                title="Demand"
                unit="standard requests/s"
                times={times}
                shaded={planned}
                series={[
                  { name: "Measured", values: pick("demand") },
                  { name: "Forecast", values: times.map((t) => predicted.get(t) ?? null) },
                ]}
              />
              <Chart
                title="Pods"
                unit="count"
                whole
                times={times}
                series={[
                  { name: "Ready", values: pick("ready"), stepped: true },
                  { name: "Asked for", values: pick("wanted"), stepped: true },
                ]}
              />
              <Chart
                title="Latency"
                unit="ms, over all pods"
                times={times}
                limit={{ name: "P95 objective", value: s.objective_ms }}
                series={[
                  { name: "P50", values: pick("p50_ms") },
                  { name: "P95", values: pick("p95_ms") },
                ]}
              />
              <Chart
                title="Tail latency"
                unit="ms"
                times={times}
                series={[
                  { name: "P95", values: pick("p95_ms") },
                  { name: "P99", values: pick("p99_ms") },
                ]}
              />
              <Chart
                title="Requests"
                unit="arrivals/s"
                times={times}
                series={[{ name: "Rate", values: pick("rate") }]}
              />
              <Chart
                title="Error rate"
                unit="% of completed requests"
                times={times}
                series={[
                  { name: "5xx", values: points.map((p) => (p.completed ? (100 * p.failed) / p.completed : null)) },
                  { name: "4xx", values: points.map((p) => (p.completed ? (100 * p.refused) / p.completed : null)) },
                ]}
              />
              <Chart
                title="Processor time"
                unit="cores, all pods"
                times={times}
                series={[{ name: "Cores", values: pick("cpu") }]}
              />
              <Chart
                title="Memory"
                unit="MiB, all pods"
                times={times}
                series={[{ name: "Memory", values: pick("memory").map((v) => (v === null ? null : v / 2 ** 20)) }]}
              />
              <Chart
                title="How unusual"
                unit="score of the anomaly detector"
                times={times}
                shaded={{ name: "Reported as unusual", values: pick("unusual") }}
                series={[{ name: "Score", values: pick("anomaly") }]}
              />
            </div>
          </Panel>
        ) : (
          <Panel>
            <Empty title="Nothing was measured in this period" />
          </Panel>
        )}
        <Panel title="Scaling recommendations and outcomes" flush>
          {changes.data.length ? (
            <Decisions items={changes.data} />
          ) : (
            <Empty title="No change was needed yet">
              {s.capacity === null ? "Kavach decides after the capacity of one pod is measured." : null}
            </Empty>
          )}
        </Panel>
        {me.permissions.includes("operate_kavach") && (
          <div className="grid items-start gap-6 lg:grid-cols-2">
            <Panel title="Settings">
              {/* A new key shows saved values, while live updates leave a half-filled form alone. */}
              <SettingsForm key={[s.mode, s.headroom, s.smallest, s.largest, s.anomaly_guard].join()} service={s} />
            </Panel>
            <Panel title="Fix the number of pods for a while">
              <FixForm key={String(s.manual)} service={s} />
            </Panel>
          </div>
        )}
      </div>
    </>
  );
}
