import type { Metadata } from "next";
import { Details, Empty, Notice, PageTitle, Panel } from "@/components/ui/panel";
import { TextLink } from "@/components/ui/table";
import { Tag } from "@/components/ui/tag";
import { Live } from "@/features/kavach/live";
import { ModeTag, nameOf } from "@/features/kavach/parts";
import { atSecond, count, figure, words } from "@/lib/format";
import { see } from "@/services/kavach-api";
import type { Service } from "@/types/kavach";

export const metadata: Metadata = { title: "Kavach AI" };

function health(s: Service): ["good" | "bad" | "warn", string] {
  if (!s.latest || Date.now() - Date.parse(s.latest.ended_at) > 30_000) return ["bad", "No measurements"];
  const p95 = s.latest.latency?.percentiles["95"];
  if (p95 !== undefined && p95 > s.objective_ms) return ["bad", "Slower than wanted"];
  if (s.latest.lost || s.latest.unread) return ["warn", "Some pods not measured"];
  return ["good", "Healthy"];
}

export default async function KavachPage() {
  const found = await see<Service[]>("/v1/services");
  return (
    <>
      <PageTitle note="Kavach measures both services every five seconds, forecasts their demand and prepares pods before they are needed.">Kavach AI</PageTitle>
      <Live />
      {!found.ok ? (
        <Notice tone="warn">{found.message}</Notice>
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-2">
          {found.data.map((s) => {
            const [tone, text] = health(s);
            return (
              <Panel key={s.name} title={nameOf(s.name)} action={<span className="flex gap-2"><Tag tone={tone}>{text}</Tag><ModeTag mode={s.mode} /></span>}>
                {s.latest ? (
                  <Details
                    rows={[
                      ["Demand", figure(s.latest.load, "standard requests/s")],
                      ["Forecast", s.decision?.forecast == null ? "No trusted model yet" : figure(s.decision.forecast, "standard requests/s")],
                      ["P95 latency", s.latest.latency ? `${figure(s.latest.latency.percentiles["95"])} of ${figure(s.objective_ms)} ms` : "No requests"],
                      ["Pods ready", `${s.latest.ready} of ${s.latest.wanted}`],
                      ["One pod can serve", s.capacity === null ? "Not measured yet" : figure(s.capacity, "standard requests/s")],
                      ["Shape of demand", s.latest.shape ? words(s.latest.shape) : "–"],
                      ["Workload", s.latest.unusual ? "Unusual" : "As usual"],
                      ["Last decision", s.decision ? `${words(s.decision.action)}, ${atSecond(s.decision.at)}` : "None yet"],
                      ["Windows measured", count(s.windows)],
                    ]}
                  />
                ) : (
                  <Empty title="Nothing measured yet" />
                )}
                <div className="mt-5">
                  <TextLink href={`/kavach/services/${s.name}`}>Open</TextLink>
                </div>
              </Panel>
            );
          })}
        </div>
      )}
    </>
  );
}
