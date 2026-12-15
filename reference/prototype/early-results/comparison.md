# Strategy comparison (20260926T051123Z-d28b1bf6)

Valid runs: 8 of 9 attempts; research-eligible: 0.
Invalid attempts by strategy: HPA_TUNED 0/4; STATIC 1/5 (snapshot_exceeds_interval: 1).
Negative differences favour the treatment. Unit of analysis: run, paired by block.

## HPA_TUNED − STATIC (4 complete blocks)

| metric | pairs | mean diff | 95% CI | rank-biserial | Holm p |
|---|---|---|---|---|---|
| mean_latency_ms | 4 | 73.5 | [14.67, 137.9] | 1 | 1 |
| p95_latency_ms | 4 | 400.4 | [112.3, 768.3] | 1 | 1 |
| p99_latency_ms | 4 | 676.5 | [169, 1380] | 1 | 1 |
| error_fraction | 4 | 2.315e-05 | [0, 6.944e-05] | 1 | — |
| slo_violation_s | 4 | 6 | [0, 12] | 1 | 1 |
| scaling_delay_mean_s | 4 | 30 | [16, 44] | 1 | 1 |
| capacity_deficit_s | 4 | 46 | [35.5, 58.5] | 1 | 1 |
| scaling_actions | 4 | 2.75 | [2.25, 3] | 1 | 1 |
| oscillation_reversals | 4 | 0.75 | [0.25, 1] | 1 | 1 |
| pod_seconds | 4 | -239.5 | [-308, -150.5] | -1 | 1 |
| allocated_pod_seconds | 4 | -227.5 | [-301, -132.5] | -1 | 1 |
| cpu_core_seconds | 4 | -5.708 | [-8.694, -3.421] | -1 | 1 |
| memory_gb_seconds | 4 | -8.431 | [-10.95, -5.265] | -1 | 1 |
