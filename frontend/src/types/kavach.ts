/** What Kavach answers. Demand is in standard requests per second, see docs/algorithms. */
export type Mode = "off" | "shadow" | "active";
export type Percentiles = Record<string, number>;

export type Decision = {
  id: number;
  at: string;
  mode: Mode;
  action: string;
  wanted: number;
  replicas: number;
  need: number;
  demand: number;
  forecast: number | null;
  headroom: number;
  capacity: number;
  model_id: number | null;
  reasons: string[];
  result: "not_needed" | "not_applied" | "applied" | "failed";
  inputs: Record<string, unknown>;
  settled_at?: string | null;
  outcome?: string | null;
};

export type Service = {
  name: string;
  mode: Mode;
  headroom: number | null;
  anomaly_guard: boolean;
  smallest: number;
  largest: number;
  objective_ms: number;
  manual: number | null;
  manual_until: string | null;
  capacity: number | null;
  capacity_measured_at: string | null;
  windows: number;
  latest: {
    ended_at: string;
    seconds: number;
    arrivals: number;
    completed: number;
    refused: number;
    failed: number;
    cpu: number | null;
    memory: number | null;
    anomaly: number | null;
    endpoints: Record<string, number>;
    load: number;
    ready: number;
    wanted: number;
    starting: number;
    lost: number;
    unread: number;
    shape: string | null;
    unusual: boolean;
    latency: { average: number; percentiles: Percentiles } | null;
  } | null;
  decision: Decision | null;
};

export type Telemetry = {
  step_seconds: number;
  points: {
    at: string;
    demand: number;
    rate: number;
    completed: number;
    refused: number;
    failed: number;
    average_ms: number | null;
    p50_ms: number | null;
    p95_ms: number | null;
    p99_ms: number | null;
    ready: number;
    wanted: number;
    starting: number;
    cpu: number | null;
    throttled: number | null;
    memory: number | null; // bytes
    db_wait_ms: number | null;
    anomaly: number | null;
    unusual: boolean;
    run_id: number | null;
  }[];
};

export type Forecasts = {
  accuracy: { checked: number; mae: number; rmse: number; last_value_mae: number } | null;
  points: { at: string; predicted: number; actual: number | null }[];
};

export type Report = { mae: number; rmse: number; smape: number | null; shortfall_rising: number };
export type Detection = { precision: number; recall: number; f1: number; false_per_hour: number };
export type Model = {
  id: number;
  kind: "forecast" | "anomaly";
  algorithm: string;
  schema_version: number;
  horizon: number;
  state: string;
  trained_from: string;
  trained_to: string;
  windows: number;
  bytes: number;
  metrics: { against?: string[]; algorithms?: Record<string, { test?: Partial<Report & Detection> }> };
  created_at: string;
};

export type Training = {
  id: number;
  trigger: string;
  asked_at: string;
  started_at: string | null;
  finished_at: string | null;
  outcome: string | null;
  detail: Record<string, unknown> | null;
};

export type RunResult = {
  requests: number;
  p95_ms: number | null;
  p99_ms: number | null;
  windows: number;
  windows_failed: number;
  pod_seconds: number | null;
  over_objective_share: number;
};
export type Run = {
  id: number;
  name: string;
  purpose: string;
  plan: { block?: number; stage?: string };
  family: string;
  strategy: string;
  started_at: string;
  finished_at: string | null;
  valid: boolean | null;
  reason: string | null;
  result: Record<string, RunResult> | null;
};
export type Happening = {
  id: number;
  at: string;
  actor: string;
  action: string;
  service: string | null;
  detail: Record<string, unknown>;
};
