# Experiment protocol (pre-calibration draft)

RQ1 and RQ2 and H1/H2 are frozen in RESEARCH_BASELINE.md sections 5–6. H1 tests
future-RPS forecasting against last-value; H2 tests the latency/reliability versus
resource/stability trade-off against calibrated static and tuned HPA. Negative
results are acceptable. No hypothesis has yet been tested.

Before comparative runs, measure one-pod saturation and readiness delay. Freeze
safe per-pod RPS, SLO, replica bounds and controller settings using calibration
and validation runs only. Candidate SLO p95 <300 ms and errors <1% is provisional.

Use identical image digest, pod resources, probes, workload trace/seed, sampling
interval and duration across strategies. Static N is calibrated. Tuned HPA uses
autoscaling/v2 with documented CPU target, stabilization, limits and policies.
Its tuning uses separate calibration data. Keep HPA absent during static and
active Kavach runs to avoid competing writers.

Scenarios: steady, ramp, flash, repeated burst, oscillatory, sustained overload,
hybrid, recovery. At least five repetitions per strategy/scenario; ten preferred.
Block by scenario/seed and randomize strategy order within blocks. Exclude the
same explicit warm-up interval and allow readiness/reset/cooldown between runs.

Phase 3 baseline validation is frozen in
`experiments/plans/phase3-baselines.yaml`: two identical-trace blocks each for
flash and oscillatory, with balanced Static-first/HPA-first order. The matrix
executor snapshots the plan, records its hash and commit, and stops after an
invalid slot so infrastructure faults cannot silently contaminate later blocks.
This eight-run engineering matrix does not replace the final protocol's minimum
five repetitions per scenario and strategy.

Every immutable raw run includes run_id, git commit, configuration hash, image
digest, strategy/scenario/seed, UTC start/end, Kubernetes version, host snapshot,
raw metric path and validation status. Missing required streams, saturation of
the generator, or manual intervention invalidate the run; retain all artifacts.

Partition runs in time order with disjoint train/validation/test sets. Feature
windows and forecast labels may not cross split boundaries. Freeze all settings
before final test. Report MAE/RMSE/sMAPE (both-zero contributes zero); if MAPE is
used, document excluded zero targets and their count.

Report latency, errors, SLO duration, decision/ready delays, scaling actions and
oscillation, pod-seconds, CPU-core-seconds and memory-GB-seconds. Distinguish
offered, admitted and completed demand to expose coordinated-omission bias.
Use paired/block-aware comparisons, effect sizes and uncertainty intervals;
avoid treating per-second samples as independent experimental repetitions.

## Phases 5-9, frozen before any live controller run

Forecasting and pattern models train only on non-research runs and simulated
measurement (D023, D024). The primary horizon is 10 s (D022). The deployed
forecaster is the lowest validation-MAE model at that horizon, and the
classifier is the highest validation macro-F1 model. Test splits are scored
once and never used for selection.

Phase 7 (`experiments/plans/phase7-shadow.yaml`) runs tuned HPA on all eight
scenarios with Kavach in SHADOW. The gate (`python -m experiments.gates shadow
<matrix>`) requires all of the following:
- a passing matrix;
- targets always within bounds;
- no stale-metric action and no shadow write;
- decision logs covering at least 90% of ticks;
- only known reason codes;
- at most three direction reversals in any 120 s window.

Phase 8 (`phase8-active.yaml`) runs KAVACH ACTIVE on all eight scenarios
against the same criteria, and also requires zero actuation errors.

Phase 9 (`phase9-final.yaml`) is 8 scenarios x 5 repetitions x 3 strategies,
120 runs. Strategy order is shuffled within every block from seed 240005, and
the matrix is executed as five exact replicate slices (D027). Analysis
(`python -m experiments.analysis <matrix ids> --out <dir>`) uses the run as the
unit and pairs runs by block. It reports:
- mean and median differences;
- seeded bootstrap 95% CIs from 10,000 resamples;
- Wilcoxon signed-rank p-values, Holm-corrected within each comparison;
- matched-pairs rank-biserial effect sizes.

Metric definitions are fixed in the module docstring. Invalid attempts are
listed, never dropped.
