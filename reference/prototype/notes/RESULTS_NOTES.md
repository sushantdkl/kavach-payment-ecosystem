# Results and evidence ledger

This ledger is chronological. Entries before 2026-09-26 were written when no
comparative or ML results existed; the final comparison is the last entry
(Phase 9, 2026-09-28), and the thesis chapters are in `docs/thesis/`.
Environment observations are in ENVIRONMENT.md.

Development smoke runs are engineering checks, not final research observations.
Gate evidence and failures will be saved under docs/evidence/; experimental raw
data belongs under experiments/raw/<unique_run_id>/ and is never overwritten.

## Phase 1 testbed gate — passed 2026-09-06

- 25 automated API/target-safety/manifest tests passed. Two third-party test-client
  deprecation warnings are recorded; lint passed after import formatting fixes.
- Docker image built with pinned Python base digest and hashed dependencies.
- kind-kavach-lab Kubernetes v1.34.0 node Ready; payment pod ready, zero restarts.
- Smoke 20260906T090923Z-f71dab03: 299 requests over 30 seconds at a 10 RPS
  ceiling, zero HTTP errors. Client mean 10 ms, p95 16 ms. Windows timer precision
  and kubectl port-forward affect these measurements. This is not calibration.
- Evidence: docs/evidence/phase1-*.{json,log} and the uniquely named smoke folder.
- Smoke metadata truthfully records a dirty documentation/evidence working tree;
  API source corresponds to commit 181e20a. Future research runs must use a
  clean experiment source tree and record cluster image IDs in run metadata.
## Phase 2 observability gate — passed 2026-09-06

- Prometheus application and cAdvisor targets healthy; metrics-server returns
  pod CPU/memory; Grafana ready with provisioned datasource.
- First unit test run: one missing-duration validation path raised TypeError;
  fixed the null handling and retained the failure log. All 48 tests now pass.
- First observation dc72d90d INVALID: cached kubelet CPU/memory timestamps too
  old and CPU windows sometimes empty. Fixed at source with fresh own-cgroup
  counters (D006), not by widening the freshness acceptance threshold.
- Observation 3f4ee284 INVALID: no initialized business counters after replacing
  the pod; the old port-forward was stale. Related smoke ebc7c06e also INVALID.
- Observation 28b279b0 PASS: 15/15 samples over 30s at 2s cadence, real traffic,
  latency, CPU/memory, replicas, restarts, pod snapshots and event stream complete.
  Parquet readback confirmed 15 rows. Every invalid artifact is retained.
- All observations are engineering-only and explicitly research-ineligible;
  Locust offered-load data and comparative baseline evidence are still pending.

## Phase 3 retained invalid capacity run — 2026-09-16

- Run 20260916T050428Z-65a3d5dd is INVALID; it is not comparative evidence.
- The single-pod sweep stayed below the provisional p95 SLO through 120 RPS and
  exceeded it at 180 RPS, but the run as a whole cannot select capacity.
- At 240 RPS, offered-load drops and missing Prometheus/cAdvisor streams failed
  validation. All 225 collector rows, 41,700 offered events, 32,050 dispatched
  outcomes, Locust errors, snapshots, and validation reasons are retained under
  `experiments/raw/20260916T050428Z-65a3d5dd/` (git-ignored raw storage).
- Root cause for the severe timing overrun was per-record JSONL flushing during
  overload. D007 batches and serializes writes; a bounded live regression must
  pass before repeating capacity calibration.
- Timing regression 20260916T054009Z-2d6fa68b ended its 60-second trace in
  59.93 seconds and retained all 5,200 offered rows. It remains INVALID by
  design because the 240 RPS interval produced 3,096 drops and missing streams.
- Post-D008 smoke 20260916T055335Z-23dcfc6d PASS: complete independent-port
  telemetry at 10 RPS. Capacity run 20260916T055511Z-d0fc7fb5 is INVALID:
  offered-load drops begin at 100 RPS and the host suspended during recovery.
  Monotonic generator lag stayed bounded; UTC advanced by roughly one hour.
- Narrow sweep 20260916T070859Z-32eb913a is INVALID because 1,418 offers dropped
  from 70 RPS upward. Its clocks and telemetry were complete; lower stages only
  bracket the next calibration: p95 76.23 ms at 50 RPS and 559.62 ms at 60 RPS.
- Nine interleaved 50/55/60 RPS trials all passed validation, but the first two
  showed order-dependent latency/CPU contamination after overload. They are not
  used to freeze capacity. D010 adds a recorded fresh-pod reset before each run;
  the unchanged trial matrix must be repeated.
- Reset-backed 50 RPS run 20260916T073223Z-47682668 passed. The immediately
  following 55 RPS attempt 20260916T073411Z-f69b99d3 was retained INVALID when
  D010 caught the prior load pod still terminating. Cleanup now waits for
  confirmed deletion before PASS; this is orchestration evidence, not capacity.
- Final reset-backed capacity matrix: 9/9 PASS, zero errors/drops. Mean p95 at
  50/55/60 RPS was 9.97/10.14/10.79 ms; mean CPU utilization was
  71.8/79.3/89.2% of request. Safe planning capacity is frozen at 50 RPS/pod,
  Static at four replicas, and HPA_TUNED at 60% CPU. These are calibration
  results, not evidence that either strategy beats another.
- D012 overload smoke 20260916T075838Z-2191fe19 is retained INVALID: 121/5,200
  offers missed the 100 ms scheduling bound. D013 changes only Locust transport
  to FastHttpUser; baseline validation remains blocked on a zero-drop rerun.
- Post-D013 run 20260916T080445Z-81a19d1d is retained INVALID: one roughly
  200 ms scheduler pause caused 29 adjacent drops. High-cardinality transport
  failures and insufficient reserved generator CPU are addressed by D014; a
  zero-drop overload regression is still required before baseline validation.
- D014 regression attempt 20260918T083847Z-baab81ce is retained INVALID before
  workload start: the payment pod never stabilized because containerd could not
  stop a stale sandbox after host suspension. Docker Desktop and WSL management
  subsequently hung during recovery. A host restart is required; this run says
  nothing about workload fidelity or strategy performance.
- D014 regression 20260923T042202Z-a0bd1ae7 is retained INVALID with 692 dropped
  offers, but it exonerates the load generator: replay held 59.91 s monotonic
  with 0.012 s discontinuity, all 5,200 records were written, and transport
  failures collapsed to one key per endpoint as D014 intended. Drops were spread
  across the whole 240 RPS stage rather than one stall. The cause was the system
  under test: at the identical 10 RPS warm-up the API showed p95 22.6 ms and
  0.139 CPU cores, against 8.8 ms and 0.052 cores on 16 September for the same
  image, because the host was running on battery at roughly 1.89 GHz. D015 now
  records host power state and invalidates non-mains runs. This run says nothing
  about strategy performance, and nothing about generator fidelity beyond the
  fact that timing and artifact completeness were correct.
- Mains-power regression 20260923T043156Z-12e0d5a1 PASSED: zero dropped offers
  of 5,200, 59.91 s monotonic replay, 0.012 s clock discontinuity, matching
  trace hash, and MAINS recorded at both ends. This clears the generator gate
  that had blocked baseline validation since 16 September. Warm-up performance
  confirms the D015 diagnosis and the D011 freeze: p95 5.21 ms at 0.044 CPU
  cores, against 8.89 ms at 0.054 on the 16 September calibration host and
  22.59 ms at 0.139 on battery. The host is marginally faster than when capacity
  was frozen, so 50 RPS/pod remains conservative and is not recalibrated. Error
  fraction under the same 240 RPS overload fell from 96% to 34%.
- Baseline matrix 20260923T043404Z-bfeade9f is retained ABORTED_INVALID at slot
  one. Its HPA_TUNED flash run 20260923T043404Z-393096e7 recorded one sample
  where Prometheus still discovered a pod that HPA had just removed. No sample
  in that run left a ready replica unscraped, so no telemetry was lost. D016
  corrects the completeness rule, which could only have fired on autoscaling
  arms. The run stays INVALID under the code it ran at and the matrix is
  repeated at the corrected commit.
- Matrix 20260923T044105Z-1d053123 is retained ABORTED_INVALID at slot one. Its
  HPA_TUNED flash run 20260923T044105Z-f0ddfc85 lost one app sample during a
  scale-up from one replica to two, and one cAdvisor sample to a scrape timeout.
  The first is a comparison between an instantaneous Kubernetes replica count and
  a scrape-delayed target list, bounded by one scrape interval (D017). The second
  is a measured tail: cAdvisor scrape duration was 0.054s median and 0.115s p95
  but peaked at 1.171s against a 1s timeout (D018). Neither run nor matrix is
  re-scored; both keep their status under the code they ran at.
- Matrix 20260923T044955Z-6fdcb9f5 is retained ABORTED_INVALID at slot one. Run
  20260923T044955Z-79155692 is correctly INVALID: a single host stall of about
  3.3 seconds at t+193s overran the collector snapshot (3.266s against a 2s
  interval), opened a 3.28s cadence gap, lost one cAdvisor scrape and dropped
  three generator offers at 192.85/194.95/195.20s, all at the same instant. The
  additional `host_on_battery_power` reason was false: charge rose from 71% to
  74% during the run, so the closing ACLineStatus read was spurious. D019
  samples power throughout a run and requires a sustained streak; D020 allows
  one bounded retry per slot with every attempt retained. No run or matrix is
  re-scored.
- Matrix 20260923T045756Z-54c17279 is retained ABORTED_INVALID after both
  attempts of slot one failed. Attempt 20260923T045757Z-a67972b3 ran entirely on
  battery: 119 of 119 power samples, charge falling 72% to 70%, and 144 dropped
  offers with the same throttling signature as D015. Attempt
  20260923T050200Z-1751c5f8 recorded a 39,701-second clock discontinuity, so the
  host slept for eleven hours inside a 210-second run, and was on battery for 85
  of 116 samples. Its monotonic replay was still 209.96s, so the generator kept
  time throughout and D009's dual-clock check is what exposed the suspension.
  Neither attempt says anything about strategy performance. D019 correctly
  separated this sustained battery state from the earlier single-sample misread,
  and D021 now defers idle sleep for the duration of a run.

## Phases 5 and 6: pipeline evaluation, gates not yet met (2026-09-26)

Reports: `docs/evidence/phase5-forecast-report.json` and
`phase6-pattern-report.json`, both generated at commit 37e341b. A rerun gave
identical numbers and an identical artifact hash, so training is deterministic.
These are engineering evaluations only. The Phase 5/6 gates need measured runs
of the canonical scenarios, which the Phase 3 matrix will provide. No
research-eligible run exists, and none may ever train a model (D023).

Forecasting on measured runs uses 23 validated calibration runs (Static only,
near-constant rates), split chronologically at run boundaries into 13/4/6 runs.
Test MAE at the nominal 5/10/15/30 s horizons (effective 6/10/16/30 s) is shown
below, in req/s:

| horizon | last value | EWMA | RF | XGB |
|---|---|---|---|---|
| 5 s | 6.19 | 6.23 | 6.21 | 6.31 |
| 10 s | 7.21 | 6.98 | 7.21 | 7.22 |
| 15 s | 6.46 | 6.53 | 6.46 | 6.41 |
| 30 s | 0.02 | 0.02 | 0.04 | 0.03 |

No model meaningfully beats last-value, which is expected on constant-rate
calibration traces. At 30 s, only the long constant-rate runs have enough
samples (40 test samples), which is why the error is near zero there. This
evaluation says nothing about bursts and does not test H1.

Forecasting on simulated measurement uses eight randomised shape families with
seeds 0-29, 30-39 and 40-49 for train, validation and test (6,606 test samples
at 10 s). Test MAE at 10 s: last value 37.38, EWMA 38.41, RF 21.59, XGB 21.58
req/s, a 42% skill over last-value for the tree ensembles. Skill falls to 33%
at 15 s and 7% at 30 s, and is 55% at 5 s. The deployed forecaster is the
10 s Random Forest, selected by validation MAE (D022). This is simulated
evidence about the pipeline, not measured evidence about the testbed.

The pattern classifier was trained on simulated measurement (D024). XGBoost
was selected by validation macro-F1 (0.822). Held-out generated families score
accuracy 0.856 and macro-F1 0.853. The eight canonical scenario files,
simulated with a different noise seed, score only 0.643 accuracy and 0.650
macro-F1, which is a real distribution shift. On the calibration runs'
stage labels the accuracy is 0.976 but macro-F1 only 0.58, because those runs
contain almost only steady stages. The most important features are
direction-change count, level, and level relative to the 60 s mean.

Typical failures occur at stage onsets. With one new sample, the step from 7 to
19 req/s is ambiguous between steady and ramp. Per-class metrics, confusion
matrices and failure examples are in the report and on the dashboard's model
evaluation view.

Controller verification so far is offline only. Policy invariants were checked
by unit and randomised tests (6,000 random decisions). The closed loop was run
against the offline simulator (D029), which is not evidence. No live SHADOW or
ACTIVE run exists.

## Phase 3 matrix attempt on 2026-09-26: retained ABORTED_INVALID

Matrix 20260926T044306Z-cbe1d352 was the unattended pipeline's first attempt,
on mains power after a cold kind restart. Slot one (HPA_TUNED, flash) failed
twice:

- Run 20260926T044307Z-c85a6284 is INVALID. The Locust export failed on an
  absolute Windows path (D031). Its artifacts, recovered afterwards, also show
  75 dropped offers at trace offsets 87-116 s. Those drops came from the system
  under test, not the host: power stayed on MAINS for 121/121 samples, the
  longest collector snapshot was 0.20 s, and a concurrent dashboard screenshot
  session had ended about 70 s before the first drop. The HPA was blind
  (`FailedGetResourceMetric`) and never scaled, so one saturated pod hit its CPU
  limit and readiness flapped (D032).
- Run 20260926T044711Z-f4941909 is INVALID because it refused to reset while the
  previous load pod still existed. That is the isolation guard working.

Neither run says anything about strategy performance. The pipeline was stopped
and fixed, and it restarted at the corrected commit.

## Phase 3 matrix 20260926T045317Z-80a8f98e: retained ABORTED_INVALID

This was the first attempt at the corrected commit f79f1a7.
- Slots 1 and 2 (flash-1) PASSED. Run 20260926T045317Z-7c39d5f0 (HPA_TUNED) had
  metrics ready before load (D032). The HPA scaled 1 → 4 → 5 → 6 pods; there
  were zero errors over 10,800 requests, and client p95 was 664 ms after
  warm-up. Run 20260926T045715Z-e379ca3c (STATIC, 4 pods) also passed.
- Slot 3 (oscillatory-1, STATIC) failed both attempts.
  - Run 20260926T050114Z-561b9eb4 recorded a 6.92 s whole-host stall at
    05:04:13 UTC: a snapshot overran its interval, a cadence gap opened, and
    offers were dropped.
  - Run 20260926T050515Z-8610beb2 had no stall, but dropped 34 of 17,400 offers
    at trace offsets 52-56 s, inside the first 180 RPS burst.
  - Server latency around the drops was healthy (median 7-62 ms, maximum
    210 ms). The generator's maximum scheduling lag reached the 100 ms bound,
    and the pending-request pool (limit 2,000) was far from full. The drops
    therefore came from the single-threaded dispatcher falling behind, not from
    the system under test.
  - Host state: MAINS throughout, charging from a deep discharge, and the CPU
    boosting (156-170% processor performance), not throttled. A separate user
    application (the Kilo coding agent) was measured using about 10% of all
    logical CPUs (roughly 1.2 cores) while idle between runs. This session's
    own activity was light but not zero.
- The zero-drop rule (D012) is not relaxed. Both attempts keep their INVALID
  status, and the pipeline retries with a new matrix. Recommendation: close
  other CPU-heavy applications while matrices run.

## Run 20260926T051928Z-9a4b2f6e: INVALID, disturbed by this session

This is Phase 3 matrix 20260926T051123Z-d28b1bf6, slot 3 (oscillatory-1,
STATIC), attempt 1. From 05:21:56 UTC, collector snapshot times rose from about
0.15 s to 0.6-2.05 s. Two snapshots exceeded the 2 s interval (validation rows
62 and 65). The rise began exactly when a pytest run of the new transformer
module started on the same host. That run imported PyTorch and trained a small
model, at Windows idle priority with one thread. Idle priority did not isolate
the kind VM. Any CPU-heavy development work is now deferred until the pipeline
finishes, and the full transformer training runs as a post-pipeline job. The
run keeps its INVALID status and says nothing about strategy performance.

Slot 3 had also failed at validation row 62 this morning (run
20260926T050114Z-561b9eb4, a 6.92 s stall at t = 154 s). That repeat position
is noted, but not explained by this session's activity. If later
oscillatory/STATIC attempts fail near t = 150 s on a quiet host, the scenario's
180-to-10 RPS transition should be investigated as a collector-side trigger.

## Phase 3 baseline gate: PASSED on 2026-09-26

Matrix 20260926T051123Z-d28b1bf6 ran at commit f79f1a7 and produced all eight
slots valid: 8 of 9 attempts passed, and the one invalid attempt is retained
(20260926T051928Z-9a4b2f6e, disturbed by this session). Analysis:
`docs/evidence/phase3-analysis/` (comparison.json/.md, runs.csv, figures).

Tuned HPA minus Static (4 pods), paired within 4 blocks (2 flash, 2
oscillatory). The run is the unit of analysis; the 95% CIs are seeded
bootstrap intervals:
- p95 latency: +400 ms [+112, +768]; mean latency: +73.5 ms [+14.7, +137.9]
- capacity-deficit time: +46 s [+35.5, +58.5]; mean scaling delay: +30 s
  [+16, +44]; SLO-violation time: +6 s [0, +12]
- ready pod-seconds: -239.5 [-308, -150.5]; CPU core-seconds: -5.71 [-8.69, -3.42]
- scaling actions: +2.75; direction reversals: +0.75; error fraction was
  essentially unchanged (+2.3e-5).

Every direction is consistent across all four blocks (rank-biserial ±1). With
four pairs, the smallest attainable Wilcoxon p-value is 0.125, so every
Holm-adjusted p-value is 1. These are calibration-purpose baseline runs, not
research evidence. They show the trade-off the study targets: reactive scaling
saves capacity but lags bursts.

## Phases 4-6 re-evaluated with the Phase 3 runs (ml_train at 2b82153)

- Phase 4 dataset: 33 validated non-research runs, split chronologically at run
  boundaries into 19/6/8. The split is leakage-free, with two strategies and two
  canonical scenarios (flash, oscillatory). All 8 test runs are canonical-scenario
  runs; train contains only calibration and smoke traces.
- Phase 5 forecasting, measured: on the 8 unseen burst runs, no refitted model
  beats last value. Test MAE at 10 s: last value 65.31, EWMA 66.67, Random
  Forest 65.36, XGBoost 65.33 req/s. Skill was -6.9% to +1.0% at every horizon.
  This does not support H1 on measured data, but the comparison is confounded:
  the chronological split left the measured training set with no bursts at all.
  The deployed model is trained on simulated bursts, so its sim-to-real transfer
  to these runs is scored separately (`ml.transfer`,
  phase5-transfer-report.json). That report is produced after the pipeline so
  the host stays quiet.
- The deployed artifacts retrained at 2b82153 are byte-identical to those
  trained at 37e341b (SHA-256 a2258030... forecaster, 56c3182b... classifier),
  so training is reproducible across commits and data refreshes. The pattern
  model trains on simulated data only.
- Phase 6 pattern classifier (XGBoost): on the measured runs' stage labels,
  accuracy is 0.699 and macro-F1 0.488. This is lower than the simulated test
  set (0.853) and the canonical scenarios simulated (0.650). The sim-to-real gap
  is reported as a limitation.

## Phase 7 matrix 20260926T055350Z-584a66f3: retained ABORTED_INVALID; rule corrected (D036)

- steady-1 run 20260926T055350Z-3164a07b and ramp-1 run
  20260926T055757Z-a088b1ef PASSED, and both meet every shadow-gate criterion.
  - Steady: Kavach recommended 1.37 pods on average against HPA's 1.00.
  - Ramp: Kavach recommended 3.38 pods against HPA's 1.66.
  - In both runs the recommendation covered observed demand on 100% of fresh
    ticks, with at most one direction reversal per 120 s and no writes.
- flash-1 failed both attempts under D032. Run 20260926T060157Z-df8fcd3b: the
  HPA stalled at one replica for the whole flash while the only pod flapped
  unready, and generator drops followed. Run 20260926T060557Z-599ac894: the HPA
  scaled 1 -> 4 at t = 96 s and to 6 at t = 126 s. Its one flagged failure was
  newly readied pods not yet scraped.
- Diagnosis (D036): D032 counted stale HPA events from earlier runs and treated
  documented HPA behaviour as an infrastructure fault. It also misattributed
  run 20260926T044307Z-c85a6284 to a cold metrics-server; that run shows the
  same stall pattern.
- A retry matrix, 20260926T061110Z-ffd698d8, was stopped by the operator during
  its first run so the pipeline would not continue under the flawed rule. That
  run, 20260926T061110Z-b3e69ac2, is recorded INVALID (operator_abort), and its
  generator artifacts were recovered.
- The pipeline restarted at 9e2e2e5 with D036. No run is re-scored.

## Sim-to-real forecasting and the transformer extension (generated at 8e96354)

These reports were produced by the post-pipeline job after the pipeline stopped
at 07:37 UTC, from the data present at that time.

- Sim-to-real transfer (`phase5-transfer-report.json`). The deployed 10 s
  Random Forest was trained on simulated measurement only, and no measured run
  has ever trained it. It was scored once on the 10 most recent validated
  measured runs (Phase 7 shadow runs) against last value on the same 765
  samples:

  | | MAE (req/s) | RMSE | sMAPE |
  |---|---|---|---|
  | Deployed Random Forest | 16.32 | 25.76 | 27.1% |
  | Last value | 24.57 | 50.55 | 30.4% |

  That is 33.6% MAE skill, and RMSE is roughly halved (large burst errors
  shrink most). This supports H1 for the deployed model on measured data. It
  complements the refitted-model result above (no skill), which was confounded
  by a burst-free measured training set. The deployed classifier reached
  accuracy 0.623 and macro-F1 0.560 on these runs.
- Transformer extension (`phase6-transformer-report.json`, D035). A 2-layer
  encoder with 18,502 parameters, trained from scratch in 305 s (31 epochs);
  single-window inference takes 1.0 ms. It compares with the frozen XGBoost
  classifier as follows:

  | Evaluation set | Transformer macro-F1 | XGBoost macro-F1 | Exact McNemar p |
  |---|---|---|---|
  | Generated validation | 0.866 | 0.822 | 7.5e-20 |
  | Generated test | 0.901 | 0.853 | 1.0e-27 |
  | Canonical scenarios (simulated) | 0.773 | 0.650 | 1.2e-14 |
  | Measured runs | 0.663 | 0.521 | 1.5e-11 |

  On measured runs the transformer alone was correct on 407 windows and XGBoost
  alone on 236. Architecture and training settings were fixed before training,
  with no tuning on these sets. The controller keeps XGBoost for Phases 7-9, so
  the transformer is a finding for future work, not a change to the evaluated
  system.
- In the Phase 7 shadow runs, the dashboard's Box 1 shows the forecast-health
  gate working. In oscillatory run 20260926T072443Z-d447a484 the forecast was
  UNTRUSTED (recent sMAPE 80-120%), so capacity fell back to observed demand;
  the three target changes were SLO-breach responses (1 -> 2 -> 4 -> 5). After
  that, the oscillation guard and cooldown held 5 pods while demand alternated
  between needing 1 and 4 pods. That trades pod-seconds for stability.

## Phase 7 first PASS (superseded), Phase 8 aborts, and corrections D038-D039

- Phase 7 under D037 (commit 32ef8f5): matrix 20260926T140612Z-73bd89ee PASSED,
  with 8 of 9 attempts valid, and the shadow gate PASSED. Every run logged
  105/105 decisions, had at most one direction reversal per 120 s, and covered
  observed demand on 98.1-100% of fresh ticks. Kavach recommended about twice
  the HPA's replica-seconds; for example, steady was 892 against 350 and
  sustained overload 1,036 against 206. In sustained overload the HPA stayed at
  one replica throughout, while Kavach recommended 5.03 on average. That
  report is kept as `phase7-shadow-gate-20260926T140612Z-73bd89ee-superseded.json`.
- Phase 8 at commit 32ef8f5 aborted four times. Its first matrix passed steady,
  ramp, flash and repeated_burst under ACTIVE control. Later slots, and
  eventually even steady, failed on collector snapshot overruns. Cause (D038):
  508 accumulated namespace events made the per-sample event list take
  0.7-6.1 s. After archiving and clearing, the same call took 9-72 ms.
- The shadow evidence also exposed controller miscalibration (D039). CPU at
  91-105% of the request, which is healthy per calibration, counted as a
  breach, and each breaching tick added a replica, so steady went 1 -> 6 at
  40 RPS with p95 at 10 ms. The controller was corrected, the Phase 8 attempt
  running at the time was stopped before load (run 20260926T155403Z-0c3c8457,
  INVALID operator_abort), and Phases 7-8 restarted at f2a473b.

## Phase 7 shadow gate: PASSED at f2a473b (after D039)

Matrix 20260926T155757Z-c98783bd produced 8 of 8 slots valid from 10 attempts.
The two invalid first attempts were a generator drop on a healthy service
(ramp) and a one-sample cAdvisor/snapshot overrun (flash); both are retained.
The shadow gate PASSED: every run logged 105/105 decisions, stayed within
bounds, took no stale-metric action and wrote nothing, with at most two
direction reversals per 120 s.

Mean replicas, Kavach recommendation against HPA actual:
- steady: 1.68 vs 1.48
- ramp: 1.90 vs 1.75
- flash: 3.75 vs 2.26
- repeated burst: 3.17 vs 3.14
- oscillatory: 3.84 vs 3.10
- sustained overload: 4.97 vs 1.00 (HPA stalled at one replica)
- hybrid: 3.95 vs 3.05
- recovery: 3.97 vs 3.48

The recommendation covered observed demand on 97.1-100% of fresh ticks. After
D039, recommendations track the HPA in steady load and exceed it mainly where
bursts or the HPA's readiness stall leave demand unserved.

## Phase 8 active gate: PASSED at f2a473b

Matrix 20260926T164421Z-478bb948 produced 8 of 8 slots valid, each on its first
attempt, with Kavach ACTIVE and no HPA present. The active gate PASSED:

- zero actuation errors;
- complete decision logs, and every target within bounds;
- no action on stale metrics;
- at most one direction reversal per 120 s.

Every scale-up request reached readiness in 3.99-8.00 s, consistent with the
calibrated 3.85 s delay at 2 s sampling. Mean targets were 1.79 (steady), 1.91
(ramp), 3.19 (flash), 3.11 (repeated burst), 4.03 (oscillatory), 5.12
(sustained overload), 3.65 (hybrid) and 4.00 (recovery).

The target covered observed demand on 93-100% of ticks in every scenario except
sustained overload (60.2%). There, 300 RPS needs all six replicas, the fleet
maximum, and the 15 s scale-up cooldown slowed the climb.

In active flash run 20260926T165237Z-c5618ffa:
- Kavach scaled 1 -> 2 at t = 78 s, three seconds after the flash began. The
  forecast was untrusted at that point, so it sized from the lagging 10 s
  observed rate.
- The cooldown then held it until t = 94 s, when it went 2 -> 5; the new pods
  were ready 6 s later.
- Outcome: 26 s of capacity deficit, zero errors, zero SLO-violation seconds,
  and p95 of 300 ms.

The 15 s cooldown, which mirrors the HPA's 15 s policy period (D025), is
recorded as a limiting design value rather than retuned during evaluation.

## Phase 9 final comparison: COMPLETE (2026-09-28)

Five replicate slices passed at commit 9c3b626:
- 20260927T190705Z-0a336ba8
- 20260927T220605Z-92362d08
- 20260927T234519Z-82f5ea75
- 20260928T012748Z-eb7eb11f
- 20260928T031547Z-fc7496c3

That gives 120 of 126 attempts valid, all research-eligible: 8 scenarios x 5
repetitions x 3 strategies, in 40 blocks. Invalid attempts by strategy:
HPA_TUNED 0/40, KAVACH 3/43 (two instrument drops, one incomplete app scrape),
STATIC 3/43 (three instrument drops). All are retained. Earlier aborted slice
matrices are retained and excluded, because they never completed. Full
analysis: `docs/evidence/phase9-analysis/` (comparison.json/.md, runs.csv, four
figures).

Pooled paired differences (the run is the unit; 40 blocks; seeded bootstrap
95% CI; Wilcoxon signed-rank p, Holm-corrected within each comparison):

| Kavach minus tuned HPA | Mean diff | 95% CI | Holm p |
|---|---|---|---|
| p95 latency (ms) | -1,139 | -2,012 to -403 | 5.4e-4 |
| mean latency (ms) | -754 | -1,352 to -237 | 5.7e-5 |
| SLO violation (s) | -22.7 | -39.7 to -7.9 | 0.018 |
| mean scaling delay (s) | -31.7 | -47.9 to -17.5 | 1.0e-5 |
| capacity deficit (s) | -33.7 | -50.2 to -18.9 | 1.1e-4 |
| error fraction | -0.115 | -0.207 to -0.024 | 0.063 |
| direction reversals | -0.03 | -0.18 to 0.13 | 1 |
| scaling actions | +1.55 | +1.15 to +1.95 | 1.0e-5 |
| ready pod-seconds | +222 | +140 to +314 | 6.2e-7 |
| CPU core-seconds | +15.3 | +4.9 to +26.5 | 9.4e-8 |

| Kavach minus Static (4 pods) | Mean diff | 95% CI | Holm p |
|---|---|---|---|
| p95 latency (ms) | +348 | +143 to +601 | 2.8e-7 |
| SLO violation (s) | +4.75 | +2.3 to +7.4 | 0.007 |
| capacity deficit (s) | -5.95 | -25.0 to +10.9 | 0.23 |
| ready pod-seconds | -81.7 | -145 to -18 | 0.083 |
| CPU core-seconds | -1.93 | -2.33 to -1.58 | 2.4e-11 |
| error fraction | +0.0024 | +0.0005 to +0.0047 | 0.23 |

| Tuned HPA minus Static | Mean diff | 95% CI | Holm p |
|---|---|---|---|
| p95 latency (ms) | +1,487 | +622 to +2,486 | 7.8e-8 |
| error fraction | +0.117 | +0.025 to +0.211 | 0.031 |
| SLO violation (s) | +27.4 | +10.7 to +46.8 | 8.5e-4 |
| ready pod-seconds | -303 | -367 to -243 | 2.6e-7 |

Per-scenario medians show where the differences come from.
- Sustained overload is where tuned HPA fails. It stalled at one replica (84
  pod-seconds, error fraction 0.923, p95 9.1 s, 178 s in SLO violation).
  Kavach's emergency scale-up avoided the stall (994 pod-seconds, error
  fraction 0.019, p95 1.8 s, 22 s violation).
- Kavach also beat HPA on p95 in oscillatory (140 vs 368 ms) and recovery
  (190 vs 433 ms).
- It was worse in flash (p95 435 vs 325 ms; 12 vs 8 s violation). The 15 s
  scale-up cooldown delays its second step (D025).
- Static at 4 pods kept p95 at 8-9 ms and zero SLO violation in every scenario,
  including 300 RPS sustained overload. The frozen 50 RPS/pod planning
  capacity (D011) is therefore conservative for this service, although the
  capacity-deficit metric, which is defined on planning capacity, charges
  Static 180 s in sustained overload.
- Kavach used fewer pod-seconds than Static in six of eight scenarios, and
  more in sustained overload and recovery.

Final ML evidence (post-pipeline job at 9c3b626):
- Sim-to-real transfer. On the latest measured test split (non-research runs),
  the deployed forecaster reached MAE 36.2 against 45.7 for last value, which is
  20.7% skill. On the earlier Phase 7 split it reached 33.6% skill.
- Transformer against XGBoost on measured runs: macro-F1 0.675 vs 0.592.
