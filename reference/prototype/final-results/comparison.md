# Strategy comparison (20260927T190705Z-0a336ba8, 20260927T220605Z-92362d08, 20260927T234519Z-82f5ea75, 20260928T012748Z-eb7eb11f, 20260928T031547Z-fc7496c3)

Valid runs: 120 of 126 attempts; research-eligible: 120.
Invalid attempts by strategy: HPA_TUNED 0/40; KAVACH 3/43 (generator_drops_or_missing_requests: 2, incomplete_app_scrapes: 1); STATIC 3/43 (generator_drops_or_missing_requests: 3).
Negative differences favour the treatment. Unit of analysis: run, paired by block.

## KAVACH − HPA_TUNED (40 complete blocks)

| metric | pairs | mean diff | 95% CI | rank-biserial | Holm p |
|---|---|---|---|---|---|
| mean_latency_ms | 40 | -754.3 | [-1352, -237.3] | -0.7561 | 5.707e-05 |
| p95_latency_ms | 40 | -1139 | [-2012, -403.2] | -0.6707 | 0.0005398 |
| p99_latency_ms | 40 | -783.8 | [-1366, -279.6] | -0.439 | 0.04403 |
| error_fraction | 40 | -0.1145 | [-0.2066, -0.02418] | -1 | 0.0625 |
| slo_violation_s | 40 | -22.65 | [-39.7, -7.9] | -0.7602 | 0.01832 |
| scaling_delay_mean_s | 40 | -31.71 | [-47.85, -17.53] | -1 | 1.028e-05 |
| capacity_deficit_s | 40 | -33.65 | [-50.15, -18.9] | -0.8693 | 0.0001055 |
| scaling_actions | 40 | 1.55 | [1.15, 1.95] | 0.9735 | 1.028e-05 |
| oscillation_reversals | 40 | -0.025 | [-0.175, 0.125] | -0.1429 | 1 |
| pod_seconds | 40 | 221.8 | [139.7, 313.6] | 0.9854 | 6.166e-07 |
| allocated_pod_seconds | 40 | 211.7 | [136.3, 296.1] | 0.9817 | 6.262e-07 |
| cpu_core_seconds | 40 | 15.34 | [4.858, 26.51] | 0.9146 | 9.408e-08 |
| memory_gb_seconds | 40 | 7.522 | [5.019, 10.33] | 0.9854 | 3.311e-10 |

## KAVACH − STATIC (40 complete blocks)

| metric | pairs | mean diff | 95% CI | rank-biserial | Holm p |
|---|---|---|---|---|---|
| mean_latency_ms | 40 | 42.41 | [20.44, 67.19] | 0.8878 | 3.132e-07 |
| p95_latency_ms | 40 | 347.8 | [142.5, 601.2] | 0.8927 | 2.786e-07 |
| p99_latency_ms | 40 | 877.5 | [412.7, 1399] | 0.8976 | 2.484e-07 |
| error_fraction | 40 | 0.00238 | [0.000488, 0.004662] | 1 | 0.227 |
| slo_violation_s | 40 | 4.75 | [2.3, 7.4] | 1 | 0.006836 |
| scaling_delay_mean_s | 40 | -10.48 | [-28.6, 5.9] | 0.3978 | 0.227 |
| capacity_deficit_s | 40 | -5.95 | [-24.95, 10.9] | 0.3978 | 0.227 |
| scaling_actions | 40 | 3.325 | [2.925, 3.7] | 1 | 2.786e-07 |
| oscillation_reversals | 40 | 0.325 | [0.175, 0.5] | 1 | 0.003906 |
| pod_seconds | 40 | -81.65 | [-145.4, -18.25] | -0.4463 | 0.08326 |
| allocated_pod_seconds | 40 | -71.05 | [-136.4, -6.448] | -0.3846 | 0.1814 |
| cpu_core_seconds | 40 | -1.931 | [-2.334, -1.575] | -1 | 2.365e-11 |
| memory_gb_seconds | 40 | -1.502 | [-4.718, 1.884] | -0.2659 | 0.227 |

## HPA_TUNED − STATIC (40 complete blocks)

| metric | pairs | mean diff | 95% CI | rank-biserial | Holm p |
|---|---|---|---|---|---|
| mean_latency_ms | 40 | 796.7 | [264.9, 1416] | 0.9439 | 1.281e-08 |
| p95_latency_ms | 40 | 1487 | [622, 2486] | 0.9146 | 7.84e-08 |
| p99_latency_ms | 40 | 1661 | [765.4, 2686] | 0.9 | 1.63e-07 |
| error_fraction | 40 | 0.1169 | [0.02466, 0.2107] | 1 | 0.03125 |
| slo_violation_s | 40 | 27.4 | [10.7, 46.75] | 1 | 0.0008506 |
| scaling_delay_mean_s | 40 | 21.23 | [15.97, 26.57] | 1 | 9.217e-06 |
| capacity_deficit_s | 40 | 27.7 | [21.1, 34.5] | 1 | 9.217e-06 |
| scaling_actions | 40 | 1.775 | [1.35, 2.2] | 1 | 9.217e-06 |
| oscillation_reversals | 40 | 0.35 | [0.2, 0.5] | 1 | 0.0005484 |
| pod_seconds | 40 | -303.4 | [-367.4, -243.3] | -1 | 2.625e-07 |
| allocated_pod_seconds | 40 | -282.7 | [-342.7, -226.1] | -1 | 2.625e-07 |
| cpu_core_seconds | 40 | -17.27 | [-28.46, -6.829] | -1 | 2.365e-11 |
| memory_gb_seconds | 40 | -9.024 | [-11.01, -7.168] | -1 | 2.365e-11 |
