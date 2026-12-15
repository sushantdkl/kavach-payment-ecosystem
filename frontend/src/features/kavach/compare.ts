import type { Run } from "@/types/kavach";

export type Standing = { service: string; strategy: string; plans: number; failed: number; p95: number | null; p99: number | null; podSeconds: number | null };

const mean = (values: (number | null)[]) => {
  const known = values.filter((v) => v !== null);
  return known.length ? known.reduce((a, b) => a + b, 0) / known.length : null;
};

/**
 * Averages of the main comparison. Only plans that every strategy has finished count, because a
 * strategy that is ahead may have met easier demand.
 */
export function standings(runs: Run[]): Standing[] {
  const services = new Map<string, Map<string, Map<string, Run>>>();
  for (const run of runs) {
    if (!run.valid || run.plan.stage !== "compare") continue;
    for (const service of Object.keys(run.result ?? {})) {
      const strategies = services.get(service) ?? new Map<string, Map<string, Run>>();
      const plans = strategies.get(run.strategy) ?? new Map<string, Run>();
      services.set(service, strategies.set(run.strategy, plans.set(`${run.plan.block}-${run.family}`, run)));
    }
  }
  return [...services].flatMap(([service, strategies]) => {
    const shared = [...(strategies.values().next().value?.keys() ?? [])].filter((plan) => [...strategies.values()].every((plans) => plans.has(plan)));
    if (strategies.size < 2 || !shared.length) return [];
    return [...strategies].sort(([a], [b]) => a.localeCompare(b)).map(([strategy, plans]) => {
      const results = shared.flatMap((plan) => plans.get(plan)?.result?.[service] ?? []);
      return {
        service,
        strategy,
        plans: shared.length,
        failed: mean(results.map((r) => r.windows_failed / r.windows)) ?? 0,
        p95: mean(results.map((r) => r.p95_ms)),
        p99: mean(results.map((r) => r.p99_ms)),
        podSeconds: mean(results.map((r) => r.pod_seconds)),
      };
    });
  });
}
