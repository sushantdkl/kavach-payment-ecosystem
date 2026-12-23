import type { Metadata } from "next";
import { Empty, Notice, PageTitle, Panel } from "@/components/ui/panel";
import { Table } from "@/components/ui/table";
import { Tag, type Tone } from "@/components/ui/tag";
import { ModelButtons } from "@/features/kavach/forms";
import { nameOf, serviceName } from "@/features/kavach/parts";
import { algorithm, objection, result, trainingNow } from "@/features/kavach/training";
import { count, figure, onDayAtTime, words } from "@/lib/format";
import { currentSession } from "@/lib/session";
import { see } from "@/services/kavach-api";
import type { Model, Training, TrainingStatus } from "@/types/kavach";

export const metadata: Metadata = { title: "Models" };

const tones: Record<string, Tone> = { champion: "good", rejected: "bad", rolled_back: "bad", shadow: "warn" };

/** Why a training could not produce a model, when that happened. */
function shortfalls(t: Training): string {
  const found = Object.entries(t.detail ?? {}).flatMap(([kind, d]) => {
    if (!d || typeof d !== "object") return [];
    const result = d as { not_enough?: string; error?: string };
    const why = result.not_enough ?? (result.error ? "Training failed. Check the trainer logs." : undefined);
    return why ? [`${words(kind)}: ${why}`] : [];
  });
  return found.join(". ") || "–";
}

/** Says what the trainer is doing, or why it is not training. */
function TrainingNow({ status }: { status: TrainingStatus }) {
  const now = trainingNow(status);
  return (
    <Notice tone={now.tone}>
      <p className="font-semibold">{now.title}</p>
      <p className="mt-1 max-w-[75ch]">{now.detail}</p>
      {now.health && <p className="mt-1 max-w-[75ch]">{now.health}</p>}
    </Notice>
  );
}

export default async function ModelsPage() {
  const me = await currentSession();
  const services = await Promise.all(
    Object.keys(serviceName).map(async (name) => ({
      name,
      models: await see<Model[]>(`/v1/services/${name}/models?limit=20`),
      trainings: await see<Training[]>(`/v1/services/${name}/trainings?limit=10`),
      status: await see<TrainingStatus>(`/v1/services/${name}/training-status`),
    })),
  );
  return (
    <>
      <PageTitle note="A new model is tested on newer data than it learned from. It is used only if it beats both the model in use and the best simple rule.">
        Models
      </PageTitle>
      <div className="grid gap-10">
        {services.map(({ name, models, trainings, status }) => {
          if (!models.ok || !trainings.ok)
            return (
              <Notice key={name} tone="warn">
                {models.ok ? (trainings.ok ? "" : trainings.message) : models.message}
              </Notice>
            );
          const active = models.data.find((m) => m.kind === "forecast" && m.state === "champion");
          const trained = trainings.data.find((t) => t.finished_at && ["promoted", "kept"].includes(t.outcome ?? ""));
          const newest = models.data.find((m) => m.kind === "forecast" && m.metrics.algorithms);
          const tested = Object.entries(newest?.metrics.algorithms ?? {})
            .filter(([, r]) => r.test?.mae !== undefined)
            .sort(([, a], [, b]) => (a.test?.mae ?? 0) - (b.test?.mae ?? 0));
          return (
            <section key={name} className="grid gap-6">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <h2>{nameOf(name)}</h2>
                {me.permissions.includes("operate_kavach") && <ModelButtons service={name} />}
              </div>
              <div className="border-l-4 border-accent pl-4">
                <h3 className="font-semibold">
                  {active
                    ? algorithm(active.algorithm) +
                      " #" +
                      active.id +
                      " · " +
                      count(active.windows) +
                      " training windows"
                    : "No active forecast in the latest model records"}
                </h3>
                <p className="text-muted">
                  {trained?.finished_at
                    ? "Last completed forecast training · " + onDayAtTime(trained.finished_at)
                    : "No completed forecast training in the latest attempts."}
                </p>
              </div>
              {status.ok ? (
                <TrainingNow status={status.data} />
              ) : (
                <Notice tone="warn">Training status unavailable. {status.message}</Notice>
              )}
              <Panel title="Saved models" flush>
                {models.data.length ? (
                  <Table
                    label={`Models of the ${nameOf(name)}`}
                    rows={models.data}
                    id={(m) => m.id}
                    columns={[
                      {
                        name: "Model",
                        cell: (m) => (
                          <span className="font-semibold whitespace-nowrap">
                            #{m.id} {algorithm(m.algorithm)}
                          </span>
                        ),
                      },
                      {
                        name: "Task",
                        cell: (m) => (m.kind === "forecast" ? `Demand ${m.horizon * 5} s ahead` : "Unusual workloads"),
                      },
                      {
                        name: "State",
                        cell: (m) => (
                          <Tag tone={tones[m.state] ?? "quiet"}>
                            {m.state === "champion" ? "In use" : words(m.state)}
                          </Tag>
                        ),
                      },
                      {
                        name: "Trained",
                        cell: (m) => <span className="whitespace-nowrap">{onDayAtTime(m.created_at)}</span>,
                      },
                      {
                        name: "Why not used",
                        cell: (m) => (
                          <span className="text-[13px]">{m.metrics.against?.map(objection).join("; ") || "–"}</span>
                        ),
                      },
                      { name: "Windows", right: true, cell: (m) => count(m.windows) },
                    ]}
                  />
                ) : (
                  <Empty title="No model yet">
                    Kavach reacts to demand until it has measured enough to learn from.
                  </Empty>
                )}
              </Panel>
              {newest && tested.length > 0 && (
                <Panel title={`Test of model #${newest.id}`} flush>
                  <Table
                    label="Errors on newer data"
                    rows={tested}
                    id={([a]) => a}
                    columns={[
                      { name: "Method", cell: ([a]) => <span className="font-semibold">{algorithm(a)}</span> },
                      { name: "MAE", right: true, cell: ([, r]) => figure(r.test?.mae) },
                      { name: "RMSE", right: true, cell: ([, r]) => figure(r.test?.rmse) },
                      { name: "sMAPE, %", right: true, cell: ([, r]) => figure(r.test?.smape) },
                      { name: "Too low while rising", right: true, cell: ([, r]) => figure(r.test?.shortfall_rising) },
                    ]}
                  />
                </Panel>
              )}
              {trainings.data.length > 0 && (
                <Panel title="Trainings" flush>
                  <Table
                    label="Trainings"
                    rows={trainings.data}
                    id={(t) => t.id}
                    columns={[
                      {
                        name: "Asked",
                        cell: (t) => <span className="whitespace-nowrap">{onDayAtTime(t.asked_at)}</span>,
                      },
                      { name: "Why", cell: (t) => words(t.trigger) },
                      {
                        name: "Outcome",
                        cell: (t) => result(t.outcome, Boolean(t.started_at)),
                      },
                      {
                        name: "Details",
                        cell: (t) => (
                          <span className="text-[13px] break-words">
                            {typeof t.detail?.why === "string" ? t.detail.why : shortfalls(t)}
                          </span>
                        ),
                      },
                    ]}
                  />
                </Panel>
              )}
            </section>
          );
        })}
      </div>
    </>
  );
}
