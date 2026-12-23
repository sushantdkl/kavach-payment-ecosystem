import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Empty, Figures, Notice, PageTitle, Panel } from "@/components/ui/panel";
import { Filters } from "@/components/ui/table";
import { Chart } from "@/features/kavach/chart";
import { FixForm, SettingsForm } from "@/features/kavach/forms";
import { Live } from "@/features/kavach/live";
import { Decisions, ModeTag, nameOf, serviceName } from "@/features/kavach/parts";
import { atTime, figure, words } from "@/lib/format";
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
  const planned = { name: "Planned workload", values: points.map((p) => p.planned) };
  const incomplete = points.reduce((n, p) => n + p.incomplete, 0);
  const gaps = incomplete
    ? ` ${incomplete} incomplete ${incomplete === 1 ? "window is" : "windows are"} left out: a pod was not read, or its counts covered more than the window.`
    : "";
  const perPod = (total: number | null, ready: number) => (total === null || !ready ? null : total / ready);
  const latest = s.latest;
  const decision = s.decision;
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
            { label: "Demand now", value: figure(latest?.load), note: "standard requests/s, arrived" },
            {
              label: "Completed now",
              value: figure(latest ? latest.completed / latest.seconds : null),
              note: "answered requests/s",
            },
            {
              label: "Pods ready",
              value: latest ? `${latest.ready} of ${latest.wanted}` : "–",
              note: latest?.starting
                ? `${latest.starting} starting · between ${s.smallest} and ${s.largest}`
                : `between ${s.smallest} and ${s.largest}`,
            },
            {
              label: "One pod can serve",
              value: figure(s.capacity),
              note: s.capacity === null ? "not measured yet" : "standard requests/s, measured",
            },
            {
              label: "Kavach recommends",
              value: decision ? `${decision.replicas} ${decision.replicas === 1 ? "pod" : "pods"}` : "–",
              note: !decision
                ? "no decision yet"
                : decision.result === "applied"
                  ? "applied"
                  : s.mode === "active"
                    ? words(decision.action)
                    : `${s.mode} mode: not applied`,
            },
            {
              label: "Headroom now",
              value: decision ? `${Math.round(decision.headroom * 100)}%` : "–",
              note: s.headroom === null ? "adaptive" : "fixed",
            },
            {
              label: "Forecast error, last hour",
              value: figure(accuracy?.mae),
              note: accuracy
                ? `${figure(accuracy.last_value_mae)} if demand stayed the same`
                : "no trusted model is forecasting",
            },
            {
              label: "Database wait",
              value: figure(points.at(-1)?.db_wait_ms ?? null, "ms"),
              note: "mean wait for a connection",
            },
          ]}
        />
        {points.length > 1 ? (
          <Panel>
            <div className="grid gap-x-10 gap-y-9 lg:grid-cols-2">
              <Chart
                title="Demand"
                unit="standard requests/s"
                about={`Requests as they arrive, each weighted by its measured processor cost. This is what Kavach forecasts, 20 s ahead.${gaps}`}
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
                about="Pods that pass their readiness check, and how many the deployment asks for. Shaded while new pods are still starting."
                whole
                times={times}
                shaded={{ name: "Pods starting", values: points.map((p) => p.starting > 0) }}
                series={[
                  { name: "Ready", values: pick("ready"), stepped: true },
                  { name: "Asked for", values: pick("wanted"), stepped: true },
                ]}
              />
              <Chart
                title="Requests"
                unit="per second"
                about={`Arrived counts a request when it reaches a pod, even if it is then refused. Completed counts answers. A gap between them means requests are waiting.${gaps}`}
                times={times}
                series={[
                  { name: "Arrived", values: pick("rate") },
                  { name: "Completed", values: pick("completed_rate").map((v) => v ?? null) },
                ]}
              />
              <Chart
                title="Error rate"
                unit="% of completed requests"
                about="5xx: the service failed or shed load. 4xx: the request was refused, for example a wrong password or MPIN."
                times={times}
                series={[
                  { name: "5xx", values: points.map((p) => (p.completed ? (100 * (p.failed ?? 0)) / p.completed : null)) },
                  { name: "4xx", values: points.map((p) => (p.completed ? (100 * (p.refused ?? 0)) / p.completed : null)) },
                ]}
              />
              <Chart
                title="Latency"
                unit="ms, over all pods"
                about="Calculated by Kavach from every single request of all pods together, not from averaged pod percentiles."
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
                about="The slowest 5% and 1% of requests. In longer periods each point shows the worst interval it covers."
                times={times}
                series={[
                  { name: "P95", values: pick("p95_ms") },
                  { name: "P99", values: pick("p99_ms") },
                ]}
              />
              <Chart
                title="Processor time"
                unit="cores"
                about="Processor time used by the service's own containers, read from each pod. Not the laptop's total use."
                times={times}
                series={[
                  { name: "All pods", values: pick("cpu") },
                  { name: "Per ready pod", values: points.map((p) => perPod(p.cpu, p.ready)) },
                ]}
              />
              <Chart
                title="Processor limit reached"
                unit="% of scheduling periods"
                about="How often the containers hit their processor limit and had to wait (CPU throttling, from the container runtime)."
                times={times}
                series={[{ name: "Throttled", values: pick("throttled").map((v) => (v === null ? null : 100 * v)) }]}
              />
              <Chart
                title="Memory"
                unit="MiB"
                about="Working-set memory of the service's containers, from the container runtime."
                times={times}
                series={[
                  { name: "All pods", values: pick("memory").map((v) => (v === null ? null : v / 2 ** 20)) },
                  {
                    name: "Per ready pod",
                    values: points.map((p) => {
                      const each = perPod(p.memory, p.ready);
                      return each === null ? null : each / 2 ** 20;
                    }),
                  },
                ]}
              />
              <Chart
                title="Database wait"
                unit="ms"
                about="Mean time a request waited for a PostgreSQL connection. Rising wait with idle processors means the database, not the pods, is the limit."
                times={times}
                series={[{ name: "Wait", values: pick("db_wait_ms") }]}
              />
              <Chart
                title="How unusual"
                unit="score of the anomaly detector"
                about="Empty until an anomaly detector has been trained and judged on planned unusual workloads."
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
