import type { NextRequest } from "next/server";
import { readPurpose } from "@/features/kavach/purposes";
import { csv, download } from "@/lib/report";
import { see } from "@/services/kavach-api";
import type { Run } from "@/types/kavach";

export async function GET(request: NextRequest) {
  const purpose = readPurpose(request.nextUrl.searchParams.get("purpose"));
  const found = await see<Run[]>(`/v1/runs?limit=1000${purpose && `&purpose=${purpose}`}`);
  if (!found.ok) return new Response(found.message, { status: 503 });
  const rows = found.data.flatMap((run) =>
    Object.entries(run.result ?? {}).map(([service, r]) => ({
      run: run.name,
      purpose: run.purpose,
      demand: run.family,
      scaling: run.strategy,
      service,
      started_at: run.started_at,
      finished_at: run.finished_at,
      valid: run.valid,
      reason: run.reason,
      requests: r.requests,
      p95_ms: r.p95_ms,
      p99_ms: r.p99_ms,
      windows: r.windows,
      windows_failed: r.windows_failed,
      slow_share: r.over_objective_share,
      pod_seconds: r.pod_seconds,
    })),
  );
  return download(csv(rows), `experiments${purpose && `-${purpose}`}.csv`);
}
