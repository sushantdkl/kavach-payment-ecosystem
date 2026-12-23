import Link from "next/link";
import { Details, Empty, Notice, Panel } from "@/components/ui/panel";
import { Tag } from "@/components/ui/tag";
import { Chart } from "@/features/kavach/chart";
import { Live } from "@/features/kavach/live";
import { ModeTag, nameOf } from "@/features/kavach/parts";
import { atSecond, onDay, count, figure, words } from "@/lib/format";
import { see } from "@/services/kavach-api";
import type { Service, Telemetry } from "@/types/kavach";

export const metadata = { title: "Kavach AI" };

function health(s: Service): ["bad" | "warn" | "good", string] {
  const w = s.latest;
  if (!w || Date.now() - Date.parse(w.ended_at) > 30000) return ["bad", "Stale or missing"];
  if (!w.ready) return ["bad", "No ready pods"];
  if (w.lost || w.unread) return ["warn", "Partial readings"];
  if ((w.latency?.percentiles["95"] ?? 0) > s.objective_ms) return ["warn", "Above P95 target"];
  if (w.failed) return ["warn", "Server errors"];
  return ["good", "Healthy"];
}
async function ServiceView({ service: s }: { service: Service }) {
  const w = s.latest,
    d = s.decision;
  const [tone, status] = health(s);
  const path = "/kavach/services/" + s.name;
  const data = await see<Telemetry>("/v1/services/" + s.name + "/telemetry?minutes=15");
  const points = data.ok ? data.data.points : [];
  const capacity = w && s.capacity !== null ? w.ready * s.capacity : null;
  const baseline = d?.inputs.baseline;
  const horizon = d?.inputs.horizon_seconds;
  const fresh =
    d &&
    w &&
    Date.now() - Date.parse(w.ended_at) <= 30000 &&
    Math.abs(Date.parse(d.at) - Date.parse(w.ended_at)) < 5000 &&
    s.mode !== "off";
  const rate = w && w.seconds > 0 ? w.arrivals / w.seconds : null;
  const metrics = [
    ["Requests/s", figure(rate)],
    ["P95 · ms", figure(w?.latency?.percentiles["95"])],
    ["P99 · ms", figure(w?.latency?.percentiles["99"])],
    ["5xx errors", w?.completed ? figure((100 * w.failed) / w.completed, "%") : "–"],
  ];
  return (
    <Panel
      title={nameOf(s.name)}
      action={
        <span className="flex gap-2">
          <Tag tone={tone}>{status}</Tag>
          <ModeTag mode={s.mode} />
        </span>
      }
    >
      {!w ? (
        <Empty title="Waiting for the first observation" />
      ) : (
        <>
          <p className="mb-4 text-sm text-muted">
            Last sample{" "}
            <time dateTime={w.ended_at}>
              {onDay(w.ended_at)} · {atSecond(w.ended_at)} NPT
            </time>{" "}
            · {figure(w.seconds, "s")} window
          </p>
          <dl className="mb-6 grid grid-cols-2 gap-4 border-y border-border py-4 sm:grid-cols-4 xl:grid-cols-2 2xl:grid-cols-4">
            {metrics.map(([label, value]) => (
              <div key={label}>
                <dt className="text-[13px] text-muted">{label}</dt>
                <dd className="mt-1 text-xl font-semibold">{value}</dd>
              </div>
            ))}
          </dl>
          {w.completed > 0 && w.completed < 100 && (
            <p className="mb-4 text-sm text-muted">
              {count(w.completed)} completed. {w.completed < 20 ? "P95 and P99 are" : "P99 is"} the slowest request in
              this sample.
            </p>
          )}
          {data.ok ? (
            <Chart
              title="Requests"
              unit="per second · 15 min"
              times={points.map((p) => p.at)}
              series={[{ name: "Arrivals/s", values: points.map((p) => p.rate) }]}
            />
          ) : (
            <Notice tone="warn">{data.message}</Notice>
          )}
          <h3 className="mt-5 font-semibold">Workload & capacity</h3>
          <Details
            rows={[
              ["Ready / desired", w.ready + " / " + w.wanted + " · " + w.starting + " starting"],
              [
                "CPU · memory",
                figure(w.cpu, "cores") + " · " + figure(w.memory === null ? null : w.memory / 2 ** 20, "MiB"),
              ],
              ["Demand", figure(w.load, "standard req/s")],
              [
                "Normal baseline",
                fresh && typeof baseline === "number" ? figure(baseline, "standard req/s") : "Not available",
              ],
              [
                "Forecast",
                !fresh
                  ? "No current decision"
                  : d.forecast === null
                    ? "Reactive fallback"
                    : figure(d.forecast, "standard req/s") +
                      (typeof horizon === "number" ? " · +" + horizon + " s" : ""),
              ],
              ["Capacity per pod", figure(s.capacity, "standard req/s")],
              ["Available headroom", capacity ? figure(100 * (1 - w.load / capacity), "%") : "Not measured"],
              [
                "Target headroom",
                figure(fresh ? 100 * d.headroom : s.headroom === null ? null : 100 * s.headroom, "%"),
              ],
              ["Recommended replicas", fresh ? d.replicas : "–"],
              ["Burst pattern", w.shape ? words(w.shape) : "Unknown"],
              [
                "Anomaly assessment",
                w.anomaly == null
                  ? "No score: no detector, or too little traffic"
                  : (w.unusual ? "Flagged" : "Unflagged") + " · " + figure(w.anomaly),
              ],
              ["Last decision", d ? words(d.action) + " · " + atSecond(d.at) : "None"],
            ]}
          />
          <details className="my-2 text-sm">
            <summary>API arrivals · {count(w.arrivals)} in latest sample</summary>
            <Details
              rows={Object.entries(w.endpoints)
                .filter(([, n]) => n > 0)
                .map(([route, n]) => [route, count(n)])}
            />
          </details>
        </>
      )}
      <Link href={path} className="mt-3 inline-block py-2 font-semibold text-accent underline underline-offset-4">
        Inspect {nameOf(s.name).toLowerCase()} →
      </Link>
    </Panel>
  );
}
export default async function Overview() {
  const services = await see<Service[]>("/v1/services");
  return (
    <>
      <header className="mb-6 flex flex-wrap items-center justify-between gap-4 rounded-lg bg-ink px-6 py-6 text-white">
        <div>
          <p className="eyebrow text-lime">Kavach AI</p>
          <h1 className="mt-1">Service overview</h1>
        </div>
        <Live controls />
      </header>
      {!services.ok ? (
        <Notice tone="warn">{services.message}</Notice>
      ) : !services.data.length ? (
        <Empty title="No monitored services" />
      ) : (
        <div className="grid items-start gap-5 xl:grid-cols-2">
          {services.data.map((s) => (
            <ServiceView key={s.name} service={s} />
          ))}
        </div>
      )}
    </>
  );
}
