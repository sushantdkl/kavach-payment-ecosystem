# Experiment protocol (draft)

Frozen at the end of Phase 5. Changes after that are recorded as deviations.

## Strategies

| Code | Forecast | Headroom | Retraining and anomaly safeguards |
|---|---|---|---|
| S0 | Static replicas | – | – |
| S1 | Tuned CPU HPA | by target | – |
| S2 | Kavach | 0% | No |
| S3 | Kavach | 5% | No |
| S4 | Kavach | 10% | No |
| S5 | Kavach | Adaptive | No |
| S6 | Kavach | Adaptive | Yes |
| S1b | Request-rate autoscaling | by target | Optional |

**Stage A (main thesis result):** S0, S1, S6. **Stage B (components):** S2–S5, on the two workloads where
replay shows the policies choose differently.

## Cost of the plan

Stage A: 3 strategies × 5 workloads × 5 repetitions = 75 runs. At about 12 minutes each with reset, 15
hours. Stage B: 4 × 2 × 5 = 40 runs, 8 hours. A full 7 × 5 × 5 matrix would be 175 runs and 35 hours, with
more chance of disturbance and weaker corrected statistics.

## Rules

1. Same images, limits, database contents, workload file and seed for every strategy in a block.
2. Strategy order is randomised within each block.
3. Open-loop load: requests start on schedule even when the service is slow. Planned but unsent requests
   are recorded, not dropped from latency.
4. The database is restored to a known state before every run.
5. The host is on mains power with no other heavy work.
6. Invalid runs stay on disk with a reason, and are counted per strategy.
7. Nothing is tuned on final-comparison runs.

## Analysis

The unit is a run, not a request. Paired differences within blocks, bootstrap 95% confidence intervals, a
paired Wilcoxon test with Holm correction, and effect sizes. With five pairs, the smallest two-sided
Wilcoxon p-value is 0.0625, so single-workload tests **cannot** reach 0.05. The primary test therefore
pools blocks across workloads (25 pairs), and per-workload results are descriptive. Latency is always shown
beside pod-seconds.
