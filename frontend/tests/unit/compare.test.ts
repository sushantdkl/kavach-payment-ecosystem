import { expect, test } from "vitest";
import { standings } from "../../src/features/kavach/compare";
import type { Run } from "../../src/types/kavach";

const run = (strategy: string, block: number, failed: number, more: Partial<Run> = {}): Run => ({
  id: block,
  name: `${strategy}-${block}`,
  purpose: "comparison",
  plan: { block, stage: "compare" },
  family: "spike",
  strategy,
  started_at: "2026-12-15T00:00:00Z",
  finished_at: "2026-12-15T00:10:00Z",
  valid: true,
  reason: null,
  result: { "backend-auth": { requests: 1, p95_ms: 100, p99_ms: 200, windows: 100, windows_failed: failed, pod_seconds: 600, over_objective_share: 0 } },
  ...more,
});

test("only plans that every strategy has met are averaged", () => {
  const found = standings([run("hpa-300", 1, 10), run("hpa-300", 2, 90), run("kavach-full", 1, 4)]);
  expect(found.map((s) => [s.strategy, s.plans, s.failed])).toEqual([
    ["hpa-300", 1, 0.1],
    ["kavach-full", 1, 0.04],
  ]);
});

test("invalid runs, tuning runs and a single strategy are not a comparison", () => {
  expect(standings([run("hpa-300", 1, 10), run("kavach-full", 1, 4, { valid: false })])).toEqual([]);
  expect(standings([run("hpa-300", 1, 10), run("kavach-full", 1, 4, { plan: { block: 1, stage: "tune" } })])).toEqual([]);
});
