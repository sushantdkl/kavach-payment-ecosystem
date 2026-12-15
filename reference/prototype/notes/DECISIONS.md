# Decision record

## D001 — Input precedence and baselines
Decision: master prompt controls sequencing; tuned HPA is mandatory. Preserve
original root documents, copy supplied baseline and SPEC(1).md to the canonical
docs paths. Alternative: treat spec's 'tuned if time permits' as optional.
Reason: explicit master prompt makes tuned HPA mandatory. Research consequence:
no artificially weak reactive comparator. The source documents themselves are
requirements and hypotheses, not verified experimental findings.

## D002 — Isolated local kind cluster
Decision: use a named kind cluster with a project-local kubeconfig and explicit
context. Alternative: enable Docker Desktop's global Kubernetes or Minikube.
Reason: avoid changing existing global contexts; support disposable reproduction.
Consequence: one physical machine cannot represent multi-node cloud performance.
Docker startup must succeed before cluster acceptance.

## D003 — Synthetic stateless payment fixture
Decision: deterministic signed transaction receipts, synthetic user fixture and
idempotent confirmation, no database or actual transfer. Alternative: mutable
per-pod dict or PostgreSQL. Reason: per-pod state gives false 404s when requests
land on another replica; a database adds a second scaling bottleneck.
Consequence: conclusions concern compute/IO API behavior, not payment durability,
balance mutation, fraud prevention or database-bound payment throughput.

## D004 — One process per container
Decision: one Uvicorn worker, bounded configurable deterministic CPU work and IO
delay. Alternative: multiple workers per pod. Reason: isolate horizontal replica
effects and avoid process-local Prometheus aggregation ambiguity. Consequence:
capacity is calibrated for this exact process topology and resource envelope.
Reference: https://fastapi.tiangolo.com/deployment/docker/

## D005 — Phase gates are evidence requirements
Decision: no forecasting/controller/UI implementation until prerequisite gates
pass. Alternative: scaffold the entire stack before running it. Reason: master
prompt forbids jumping forward. Consequence: an environment blocker may leave
later deliverables pending; no simulated results may stand in for cluster data.
## D006 — Fresh cgroup counters for the research collector
Decision: expose the container's own cgroup v2 CPU counter and memory working set
at each /metrics scrape; retain kubelet cAdvisor and metrics-server for independent
inspection/HPA. Alternative: relax freshness to accept 15-second cached kubelet
samples, or alter kubelet behavior. Reason: observed first live collector run had
stale CPU/memory and empty rate windows. Kubernetes hardcodes dynamic cAdvisor
housekeeping up to 15 seconds. Consequence: short-interval collector CPU is based
on actual cgroup counters with explicit read timestamps; HPA's native metrics
timing is unchanged. Same API instrumentation applies to every strategy.
Source: https://github.com/kubernetes/kubernetes/blob/v1.34.0/pkg/kubelet/cadvisor/cadvisor_linux.go

## D007 — Batched, serialized workload artifact writes
Decision: serialize concurrent request-result writes and flush JSONL every 10,000
records plus once at replay completion. Abort any request greenlets still pending
after the declared 10-second drain window. Alternative: flush after every request.
Reason: invalid capacity run 20260916T050428Z-65a3d5dd spent about 31 minutes
replaying a 450-second trace after 9,650 overload drops; per-record container
filesystem flushes amplified saturation and prevented timing fidelity. Consequence:
the offered trace, individual outcomes, and final durability are unchanged, while
an abrupt pod failure can lose a buffered tail of the artifact.
Such a run is already invalidated by request-count and trace checks.

## D008 — Independent metrics serving thread
Decision: expose the API's single in-process CollectorRegistry on container port
9000 with prometheus_client's HTTP thread; retain FastAPI `/metrics` on port 8000
for the required API contract. Prometheus discovers only the named metrics port.
Alternative: scrape `/metrics` through the saturated Uvicorn event loop, add a
second application worker, or relax completeness validation. Reason: invalid
runs 20260916T054009Z-2d6fa68b and 20260916T054239Z-a73ae880 proved the shared
event loop loses application and cgroup samples under calibration load. A second
worker would change capacity and require multiprocess metric aggregation.
Consequence: business and metrics serving share the same process, registry,
cgroup and unchanged resource envelope, but scrape scheduling is independent of
ASGI request scheduling. CPU contention can still delay scrapes and remains an
experiment validity signal.

## D009 — Dual-clock suspension detection
Decision: pace traces with the monotonic clock, record both monotonic and UTC
elapsed time, and invalidate when their difference exceeds two seconds.
Alternative: trust wall timestamps or silently realign after resume. Reason: run
20260916T055511Z-d0fc7fb5 was suspended during recovery; request pacing stayed
within 0.19 seconds on the monotonic clock while UTC advanced by about an hour.
Consequence: sleep/resume and major clock corrections cannot enter the dataset
as ordinary workload behavior. The two-second bound is validation, not tuning.

## D010 — Fresh payment pods before every experiment
Decision: after removing HPA and setting the initial replica count, reject any
leftover load pod, delete every payment pod, and require a fresh stable replica
set for ten seconds before starting the next load pod. Record deleted pod names
in `reset.json`. Alternative: reuse ready pods after only checking replica count.
Reason: the first interleaved constant-rate block showed large latency/CPU
carry-over after an invalid overload, despite replica-count stability. The API
is stateless, so pod replacement removes queued work without changing data or
image. Consequence: each run pays an identical reset/readiness procedure and
cannot inherit request backlog; warm-image startup remains a local-testbed limit.

Cleanup is part of D010: after artifact export, the runner deletes the named load
pod and waits until Kubernetes confirms it absent before a run can PASS. This
closes the asynchronous-deletion race retained in invalid attempt
20260916T073411Z-f69b99d3.

## D011 — Frozen baseline capacity and replica settings
Decision: freeze safe capacity at 50 RPS per pod, Static at four replicas, and
HPA_TUNED at 60% CPU with 1–6 replicas and the documented behavior policies.
Alternative: use the highest validated 60 RPS as capacity, set Static to six for
the declared overload, or weaken HPA with a higher target. Reason: three isolated
repeats at each of 50/55/60 RPS had zero errors/drops and about 10 ms mean p95,
but mean CPU rose from 71.8% to 89.2% of request. Fifty RPS retains headroom;
four pods cover the 180 RPS flash peak, while 300 RPS remains an intentional
overload. The 60% HPA target starts scaling before measured safe capacity.
Consequence: Static is a credible provisioned baseline rather than a straw man,
and HPA is intentionally conservative. Final results may favor either baseline.

## D012 — Offered-load concurrency bound
Decision: allow up to 2,000 pending request greenlets, derived as the hard
400 RPS ceiling times the five-second request timeout. Alternative: retain the
arbitrary 200-request cap or treat dropped offers as API errors. Reason: at a
180 RPS flash from one initial pod, the old cap filled before HPA could receive
its first useful metrics sample, invalidating the generator rather than measuring
the system. Consequence: every admitted request still has a five-second timeout,
the load pod keeps its fixed resources, and inability to schedule the trace on
time still invalidates the run. HTTP timeouts/errors remain measured outcomes.

## D013 — Fast Locust client for trace fidelity
Decision: use Locust FastHttpUser with a 2,000-connection pool and the same
five-second connection/network timeouts. Retain `Connection: close` so requests
are redistributed by the Kubernetes Service across replicas. Alternative: relax
the 100 ms generator-lag threshold or keep requests-based HttpUser. Reason: the
post-D012 240 RPS smoke stayed on time overall but missed 121 of 5,200 offers due
to client scheduling lag. Consequence: request semantics, trace, safety ceiling,
timeouts and artifact schema do not change; only the generator transport becomes
less CPU-intensive. Exact offered-trace validation remains mandatory.

Follow-up overload run 20260916T080204Z-df375d83 reduced drops from 121 to 18,
with the remaining lag coinciding with explicit artifact flushes. D007 therefore
uses a 10,000-record checkpoint so normal Python buffering, not forced storage
sync, stays off the high-rate scheduling path. Final flush remains mandatory.

## D014 — Bounded-cardinality load failures and reserved generator CPU
Decision: normalize FastHttp transport exceptions to `transport_error` before
Locust aggregates failures, and reserve one CPU (three-CPU limit) plus 256 MiB
memory (512 MiB limit) for the isolated load pod. Alternative: accept a wider
generator-lag threshold or reduce offered load. Reason: run
20260916T080445Z-81a19d1d retained all 5,200 records but dropped 29 adjacent
offers during one roughly 200 ms pause. Target timeouts contained unique signed
transaction URLs, creating thousands of distinct Locust failure keys while the
single API pod was intentionally saturated. The previous 100m CPU request also
allowed the measurement process to contend with the system under test.
Consequence: request targets, timing, five-second timeout, 400 RPS ceiling and
100 ms validity bound are unchanged. Load-generator resources remain identical
for every strategy and are recorded in each run's `load-pod.json`.

## D015 — Host power state as a measurement-validity condition
Decision: record the Win32 `ACLineStatus` power source at the start and end of
every experiment, store it in `metadata.json` as `host_power`, and invalidate any
run whose host was on battery or whose power source could not be read.
Alternative: ignore power state, or widen the generator-lag threshold until
battery-throttled runs pass. Reason: the D014 regression attempt
20260923T042202Z-a0bd1ae7 dropped 692 offers, against 29 for the otherwise
comparable pre-D014 run 20260916T080445Z-81a19d1d. Generator timing was in fact
correct — 59.91 s of monotonic replay, 0.012 s clock discontinuity, all 5,200
records written, and D014's failure normalization held cardinality at one
`transport_error` key per endpoint. The regression was in the system under test:
during the identical 10 RPS warm-up the API served p95 22.6 ms at 0.139 CPU
cores, against 8.8 ms at 0.052 cores on 16 September, from the same image. The
host is a Ryzen 5 5500U laptop that was discharging under the Balanced plan, so
firmware held the package near 1.89 GHz. The saturated pod then admitted roughly
10–18 RPS instead of 90–220, every excess offer reached its five-second timeout,
and the generator accumulated pending greenlets until scheduling lag exceeded the
unchanged 100 ms bound. Consequence: the trace, endpoint mix, timeout, 400 RPS
ceiling and 100 ms lag threshold are unchanged; this check only refuses to
compare runs measured under different sustained CPU frequency. The capacity
frozen by D011 (50 RPS/pod, Static at four replicas, HPA_TUNED at 60% CPU) was
calibrated on mains power and remains conditional on it.

## D016 — Scrape completeness is measured against ready replicas
Decision: a sample is telemetry-complete when every ready replica was scraped
(`app_targets_up >= ready_replicas`). A target that is discovered but not ready
no longer invalidates the sample; such samples are counted and reported as
`scrape_transition_samples` in `validation.json`. Alternative: keep requiring
`app_targets_up == app_targets_count`, or exclude scale transitions from
collection. Reason: matrix 20260923T043404Z-bfeade9f aborted on its first slot
because run 20260923T043404Z-393096e7 hit one such sample during an HPA
scale-down from four replicas to three. Prometheus service discovery still
listed the terminating pod for a single two-second sample. In that entire run no
sample had a ready replica go unscraped, so no telemetry was actually lost. The
stricter clause can only fire when the replica count moves, which by
construction happens under HPA_TUNED and Kavach but never under a fixed-replica
Static baseline. Leaving it would have systematically invalidated the
autoscaling arms while passing the static arm, making the comparison
unmeasurable and, if unnoticed, biased. Consequence: this removes a
strategy-dependent validity asymmetry rather than weakening a shared threshold.
A ready replica that is not scraped still invalidates the run, and every
transitional sample stays auditable in the retained artifacts. Run
20260923T043404Z-393096e7 remains INVALID under the code it ran at; the matrix
is repeated at this commit rather than re-scored.

## D017 — Bounded settling window for replica transitions
Decision: a sample may report fewer scraped targets than ready replicas only
within one scrape interval of a replica-count change. Such samples are recorded
by index as `scrape_transition_indices` in `validation.json`. A shortfall with a
stable replica count, or one persisting beyond that window, still invalidates the
run. Alternative: compare only Prometheus-derived replica counts, or drop the
completeness requirement during autoscaling. Reason: matrix
20260923T044105Z-1d053123 aborted when run 20260923T044105Z-f0ddfc85 reported
one ready replica against two during an HPA scale-up from one pod to two, then
agreed again on the next sample. The collector reads `ready_replicas` directly
from the Kubernetes API but reads target state from Prometheus, so an
instantaneous source is being compared with a scrape-delayed one. The two cannot
agree during the scrape interval in which a pod is added or removed, so every
scale event would otherwise invalidate its run. D016 corrected the same latency
on pod removal; this covers pod addition. Consequence: this is a bounded,
declared and auditable tolerance, not a general relaxation. App-derived
quantities in those samples are genuinely under-counted, so analysis must
exclude the recorded indices rather than average across them; this is stated in
docs/LIMITATIONS.md. Run 20260923T044105Z-f0ddfc85 remains INVALID under the
code it ran at.

## D018 — cAdvisor scrape timeout raised to 1500 ms
Decision: raise `scrape_timeout` for the cadvisor job alone from 1s to 1500ms,
keeping the 2s scrape interval. Alternative: tolerate occasional missing
cAdvisor samples in validation, or lengthen the scrape interval. Reason: the
same aborted run lost one cAdvisor sample. Measured over that run's window,
cAdvisor scrape duration through the apiserver proxy was 0.054s at the median
and 0.115s at p95, but peaked at 1.171s, above the 1s timeout; three of 161
scrapes failed. The loss was a timeout on a slow proxied scrape, not an
unavailable source, so the correct fix is to admit the measured tail rather than
to accept missing resource telemetry. Consequence: resource completeness remains
mandatory and unrelaxed; the timeout stays below the scrape interval so scrapes
cannot overlap. Payment-API and global timeouts are unchanged.

## D019 — Power state sampled across a run, not at two instants
Decision: poll the host power source every two seconds for the duration of a
run, record the counts and the longest consecutive battery streak in
`metadata.json`, and invalidate only when that streak reaches three samples.
Alternative: keep sampling at the start and end only, or drop the power check.
Reason: run 20260923T044955Z-79155692 recorded MAINS at its start and BATTERY at
its end, yet its battery charge rose from 71% to 74% across the run. A
discharging laptop cannot gain charge, so the final reading was a spurious
`ACLineStatus` value, and a single misread would have discarded an otherwise
valid 210-second run. Consequence: the guard still rejects what it was built to
reject. Sustained battery operation lowers sustained CPU frequency, which is
what made D015's evidence incomparable, and that state persists for far longer
than six seconds. An isolated misread no longer invalidates a run, and every
reading stays in the retained metadata for audit.

## D020 — One bounded retry per matrix slot, with every attempt retained
Decision: attempt each matrix slot at most twice. A slot that passes on either
attempt continues the matrix; a slot that fails both aborts it. Every attempt,
passing or not, is written into `matrix.json` and keeps its own immutable run
directory. Alternative: keep aborting the whole matrix on the first invalid run,
or allow unlimited retries. Reason: run 20260923T044955Z-79155692 was invalidated
by a single host stall of about 3.3 seconds at t+193s, which simultaneously
overran the collector snapshot, opened a sample cadence gap, lost a cAdvisor
scrape and cost three generator offers. That run is correctly invalid. But the
eight-slot matrix contains roughly 28 minutes of measurement, and abandoning
every completed block because of one transient host fault made the gate
practically unreachable on this hardware. A transient fault in one run cannot
contaminate the next, because each run deletes and recreates the payment pods
first. Consequence: this changes only how many attempts are made, never how an
attempt is judged; the validity rules are untouched. Retries are capped at two
so a favourable run cannot be selected from many attempts, and because failed
attempts are retained and counted, any slot that needed a retry is visible in
the evidence rather than hidden by it.

## D021 — Idle sleep deferred for the duration of a run
Decision: hold a `SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)`
request while an experiment runs, release it when the run ends, and record
whether it was held as `idle_sleep_deferred` in `metadata.json`. Alternative:
change the host power plan, or accept suspended runs. Reason: matrix
20260923T045756Z-54c17279 aborted after both attempts of its first slot failed,
and the second, run 20260923T050200Z-1751c5f8, recorded a clock discontinuity of
39,701 seconds. The host slept for just over eleven hours inside a 210-second
run. Its monotonic replay still measured 209.96s, so D009's dual-clock check is
what exposed it. Consequence: this defers only idle sleep, and only for this
process. It does not prevent a lid close, a manual sleep, or hibernation on
critical battery, and it lapses automatically if the process exits, so it cannot
leave the host configured differently than it was found. It is a mitigation for
unattended runs, not a substitute for reliable mains power; that run was also on
battery for 85 of its 116 power samples while charge fell from 70% to 62%.

## D022 — Primary forecast horizon from measured readiness
Decision: evaluate all four required horizons (5/10/15/30 s), but deploy the
smallest tested horizon that covers measured decision-to-ready delay (3.85 s,
D011) plus one 2 s controller interval, which is 10 s. At the 2 s collector
cadence a horizon is rounded up to whole samples (5 s is evaluated as 6 s) and
the effective horizon is reported beside the nominal one. Alternative: choose
the horizon with the best test error, or interpolate to a 1 s grid. Reason:
selecting on test error tunes on the test set; interpolation between samples
lets a feature at t see the sample at t+1. Consequence: the horizon is fixed
before any evaluation and forecasts never look less far ahead than stated.

## D023 — Research runs never train, select or tune a model
Decision: `ml.train` excludes every research-eligible run. Forecasters and the
pattern classifier train on calibration, Phase 3 baseline, and Phase 7/8
validation runs plus simulated measurement. The Phase 9 matrix is therefore the
unseen final test of the whole controller. Phase 4-6 gates are judged on the
non-research runs across canonical scenarios. Alternative: pool all measured
runs and split chronologically. Reason: Phase 9 runs are the evidence for H2;
letting them shape any model would tune the controller on its own test set.
Consequence: the ML gates can pass before Phase 9, and Phase 9 remains clean.

## D024 — Simulated measurement for pattern training, reported separately
Decision: train the workload-pattern classifier from randomised families of our
own scenario shapes (seeded, validated by the same trace validator), passed
through an explicit model of the collector: per-second Poisson completions, a
trailing 10 s Prometheus rate window, 2 s sampling. Seeds are split by
generation order. Every report labels these results SIMULATED_MEASUREMENT and
never pools them with measured results. Alternative: train only on measured
runs. Reason: measured runs cover few shapes and each run costs minutes of mains
power; the prompt asks for a classifier trained from our generated traces.
Consequence: the classifier's measured accuracy must still be reported from
measured runs. First results show a real shift: simulated test macro-F1 0.85,
but 0.65-0.69 on the eight canonical scenarios, whose shapes are not family members.

## D025 — Kavach holds the same actuation authority as tuned HPA
Decision: min 1 / max 6 replicas, at most +4 per step, one replica per
scale-down, 60 s scale-down stabilisation using the highest recommendation in
the window, as tuned HPA. Kavach adds a 15 s scale-up cooldown that an SLO
breach may bypass, a stale-metric hold at 6 s source age, a forecast-health
fallback (UNTRUSTED above 40% recent sMAPE, WARMING below five matured
forecasts), burst headroom by detected pattern, and an oscillation guard that
withholds a scale-down after two direction reversals within 120 s. Alternative:
give the predictive controller larger steps or bounds. Reason: a win produced by
more authority would say nothing about prediction. Consequence: differences in
Phase 9 come from decision logic and timing. The guard only ever withholds a
scale-down, so it cannot lower availability below the safety floor.

## D026 — Learned models predict demand change, never replicas
Decision: RF/XGB predict the change from the current observed rate, and the
deterministic capacity model (50 RPS/pod) turns demand into replicas.
Alternative: predict the level, or predict replicas directly. Reason: tree
ensembles cannot extrapolate beyond training targets, so predicting the level
caps forecasts at the training maximum; replica prediction is forbidden.
Consequence: every replica count is explainable from demand, capacity, headroom
and safety rules, and each is logged.

## D027 — Phase 9 executed as five replicate slices
Decision: generate the frozen 120-run plan once (seed 240005, strategy order
shuffled within every scenario x repetition block), and also five slices that
partition it exactly by repetition. The unattended pipeline runs the slices and
analysis pools them. Alternative: one 120-run matrix. Reason: about nine hours
of mains power on a laptop that has repeatedly lost power mid-run; D020 aborts a
matrix after one slot fails twice. Consequence: an abort costs one replicate,
which is retried as a new, retained matrix. Blocks, order and runs are unchanged.

## D028 — No generative language model in the control path
Decision: no LLM/SLM is used. Explanations in the dashboard are assembled
deterministically from logged decision fields. Alternative: a local advisory
LLM. Reason: the prompt allows an LLM only as an optional read-only advisor;
the controller must work without it, and an advisor would need its own accuracy
study. Consequence: nothing is described as an LLM, and every explanation is
reproducible from the decision log.

## D029 — Offline cluster simulator for tests only
Decision: `kavach/simulator.py` models readiness delay and saturation so the
closed decision loop can be tested end to end without Kubernetes. Its output is
labelled SIMULATION_ONLY_NOT_EVIDENCE and used only by tests. Alternative: rely
only on live runs. Reason: controller invariants need many adversarial cases,
and live runs are scarce. Consequence: simulator behaviour is never reported
as a result; the Phase 7/8 gates use live runs.

## D030 — Figma unavailable; design brief in code and UI_SYSTEM.md
Decision: build the dashboard directly and record its information architecture,
tokens and field mapping in docs/UI_SYSTEM.md for later import into Figma.
Alternative: stop until Figma is connected. Reason: the Figma connector needs
interactive authorisation that this session cannot perform; the prompt says not
to stop. Consequence: a Figma wireframe can be rebuilt from UI_SYSTEM.md, which
uses the backend's real field names.

## D031 — kubectl cp destinations are relative paths
Decision: pass `kubectl cp` a destination relative to the working directory, and
refuse any destination that still contains a colon. Alternative: keep absolute
paths, or use forward slashes. Reason: matrix 20260926T044306Z-cbe1d352 ran
from the pinned worktree with an absolute output path. `kubectl cp` parsed
`C:\...` as pod `C` and failed to export run 20260926T044307Z-c85a6284. Its load
pod was therefore never cleaned up, and the retry correctly refused to reset
while that pod existed. Consequence: export works wherever the raw store lives.
The stranded artifacts were copied afterwards into
`locust-recovered-after-export-failure/`; the run keeps its INVALID status and
its original reasons.

## D032 — Load never starts before the HPA's metric source sees every pod
Decision: after the per-run pod reset and replica stabilisation, every strategy
waits until metrics.k8s.io reports usage for every payment pod. Any HPA_TUNED run
whose event stream shows `FailedGetResourceMetric` or
`FailedComputeMetricsReplicas` after load start is INVALID (`hpa_blind:*`).
Alternative: a fixed sleep, or accepting such runs. Reason: the same run began
about 20 s after a cold node restart. Its HPA logged "did not receive metrics
for targeted pods" throughout the 180 RPS flash and never scaled: one pod
saturated at its 0.5-core limit, readiness flapped, and p95 reached 9.5 s.
A blind HPA is a crippled baseline. Had no other fault occurred, the run would
have passed validation and flattered Kavach, which the protocol forbids.
Consequence: all strategies share the same pre-load wait (recorded as
`metrics_ready_after_s` in `reset.json`), and a blind baseline can no longer
count as valid evidence. Earlier matrices ran on a warm cluster and
are unaffected; they are not re-scored.

## D033 — Controller inference is single-threaded and checksum-verified
Decision: when the controller loads the selected forecaster and classifier, it
sets `n_jobs=1` on the estimator. It also refuses to load any artifact whose
SHA-256 differs from the value `ml.train` recorded in `selected.json`.
Alternative: keep the training setting (`n_jobs=-1`, all 12 logical cores) and
trust the files. Reason: the controller shares one laptop with the kind cluster
under test and the load generator. A 200-tree forest predicting a single row
every 2 s gains nothing from parallelism. Bursting every core each tick would
disturb the API's CPU and could cost generator offers, charging the host,
rather than the policy, for Kavach's overhead. Consequence: controller CPU
overhead stays small and constant. A model swapped after selection cannot run
silently. Predictions are identical, because tree inference is deterministic
regardless of thread count.

## D034 — The dashboard is a local web application without a build step
Decision: serve the dashboard from FastAPI on 127.0.0.1:8050 as plain HTML, CSS
and JavaScript with self-hosted SVG charts and font. Alternative: Next.js +
TypeScript + Tailwind/shadcn (SPEC §2, marked "if desired"), or a desktop
application. Reason: the master prompt requires only a dashboard over real
APIs and data. The testbed runs offline on one laptop; a build toolchain and
npm dependency tree would add reproducibility surface without adding evidence.
A desktop wrapper would add nothing a local browser tab lacks. Consequence:
cloning the repository and running `python -m dashboard.server` is enough.
Nothing is fetched from the internet at view time. The live screen carries
every item of SPEC §14's primary screen: current and predicted RPS with
horizon, actual and recommended replicas, p95, error rate, current pattern,
controller health (derived from the decision log) and current reason.

## D035 — A from-scratch transformer classifier, compared but not deployed
Decision: implement the master prompt's optional extension, a small transformer
time-series classifier trained from scratch, and compare it with the frozen
XGBoost pattern classifier. The transformer has 2 encoder layers of width 32
with 4 heads, learned positional embeddings and a CLS token, well under 50,000
parameters. Both classifiers use the same splits and the same evaluation sets
over the same trailing 60 s window. The comparison reports per-set macro-F1,
confusion matrices, failure examples, an exact McNemar test on paired test
predictions, training time and single-window inference latency. The controller
keeps the XGBoost classifier selected in Phase 6. Alternative: replace the
controller's classifier if the transformer scores higher, or fine-tune a
pretrained or foundation model. Reason: swapping models after Phase 6 would
change the system under Phases 7-9 midway, and a model chosen on these test
sets would be tuned on them. The prompt excludes training foundation models and
forbids calling a numerical classifier an LLM. Consequence: the extension
answers whether sequence learning beats interpretable features on this task,
without disturbing the frozen controller evaluation. It is trained at idle CPU
priority with two threads so it cannot contend with running experiments.

## D036 — HPA metric failures are behaviour unless the metrics pipeline failed; D032 corrected
Decision: keep D032's pre-load wait for metrics-server, but replace its
post-run rule. D032 invalidated any HPA_TUNED run that recorded
`FailedGetResourceMetric` or `FailedComputeMetricsReplicas` after load start.
Now:
1. Each occurrence is timed by the event's own `lastTimestamp`, not by when the
   collector observed it.
2. A run is INVALID (`metrics_pipeline_fault:*`) only if a failure occurred while
   every target pod had been ready, with an unchanged count, for at least 60 s.
3. All other failures are HPA behaviour. They are counted in `summary.json` as
   `hpa_metric_failure_events` and reported, not discarded.

Alternative: keep D032, or drop the check entirely.

Reason: Phase 7 matrix 20260926T055350Z-584a66f3 aborted when both attempts of
its flash slot hit D032. The evidence showed two flaws.
- The HPA object keeps its name across runs, so failure events from earlier
  runs are re-observed in the first collector sample. Filtering on
  observation time made their inclusion a millisecond race.
- The rule treated documented HPA behaviour as a fault. In run
  20260926T060557Z-599ac894 the HPA scaled 1 -> 4 -> 6 correctly; its failure
  at t = 110 s was newly readied pods not yet scraped. In run
  20260926T060157Z-df8fcd3b the single pod saturated and flapped unready.
  Because HPA sets aside CPU from unready or recently readied pods, it
  stalled at one replica for the whole flash.

D032's root-cause attribution was also wrong. Run 20260926T044307Z-c85a6284,
blamed on a cold metrics-server, shows exactly the same failure times
(t = 95, 110, 125 and 140 s) as df8fcd3b, which had metrics confirmed ready
before load. Both are this HPA stall, not an infrastructure fault; the
pre-load wait is kept as harmless hygiene. Applied retrospectively as a
diagnostic only, the new rule finds zero metrics-pipeline faults in all five of
today's HPA flash runs.

Consequence: HPA's own failure modes are no longer excluded as measurement
faults, which had biased the comparison toward the HPA. Runs keep the status
they received at the commit they ran; none is re-scored. A validity threat
remains and is reported (LIMITATIONS.md): when the HPA stalls, overload also
causes load-generator drops, which still invalidate the run. HPA's worst runs
can therefore be under-represented among valid runs, so the analysis must
report invalid attempts by strategy and cause.

## D037 — System-caused drops and outages are outcomes; instrument faults stay invalid
Decision: attribute every dropped offer to a cause (`experiments/attribution.py`).
- **SYSTEM.** At its scheduled time, at least 100 requests were in flight, or
  the nearest collector sample (within 2.5 s) shows p95 >= 300 ms, no ready
  replica, or a service outage. The offer counts as a failed request.
- **INSTRUMENT.** Otherwise; the run is INVALID
  (`generator_drops_or_missing_requests`).

A collector sample in which no payment pod was scrapeable is an outage
observation, not missing telemetry, when all of these hold:
- Prometheus answered, with zero targets up;
- cAdvisor was scraped and there was no collection error;
- there was no ready replica, or a container restart is recorded at that
  sample or the next.

An outage sample counts as SLO-violating. Client-side error fraction becomes
(HTTP errors + system-caused drops) / offered requests after warm-up. The
denominator is therefore identical for every strategy on a trace. Latency
percentiles cover completed requests only. The per-run
`drop-attribution.json` records both counts.

Alternative: keep D012's zero-drop and complete-telemetry rules unconditionally.

Reason: D012 was calibrated as a generator-fidelity check against a healthy
service. When a strategy lets the service collapse, requests stay outstanding
and the single dispatcher falls behind. Separately, a saturated pod fails its
liveness probe, which shares the business event loop, and is restarted, so its
own metrics vanish. Both invalidated the run, so a strategy's worst failures
erased themselves from the evidence (D036), and the frozen Phase 9 plan could
not complete, because sustained overload exceeds Static capacity by design.
Across all 12 retained invalid runs with drops, the classes never mix:
- instrument drops: 1-34 per run, 0-17 requests in flight, healthy service;
- system drops: 8-7,352 per run, 286-2,001 in flight, plus one onset drop at
  42 during an SLO breach.

Their only telemetry gaps are the restart samples. The thresholds were fixed
from that separation before any run they apply to.

Consequence: counting system drops as failures can only make the failing
strategy look worse, never better, so this removes an optimistic bias without
creating a new one. Host or generator faults against a healthy service still
invalidate the run. Phase 7 is re-run under this rule; earlier runs keep the
status they received at the commit they ran and are not re-scored. The Phase 3
baseline matrix is unaffected: its eight valid runs had no drops. The SUT's
probe configuration is unchanged and identical for all strategies. Its liveness
probe sharing the business loop is recorded as a property of the system under
test (LIMITATIONS.md).

## D038 — Namespace events are archived and cleared before every run
Decision: at the start of each run, before the pod reset, write every event in
the namespace to the run's `pre-run-events.jsonl`, then clear them with one
bulk `deletecollection` call. The number cleared is recorded as
`cleared_events` in `reset.json`. Alternative: leave events to Kubernetes'
roughly one-hour expiry, or stop listing events in the collector snapshot.
Reason: all four Phase 8 matrices (20260926T144420Z-78511ced to
20260926T153302Z-7aa28ec6) aborted on snapshot overruns, stale sources and
cadence gaps. Late on, these hit even the 40 RPS steady scenario, so the fault
was growing over time rather than tracking any strategy. After hours of
back-to-back runs, with Kavach's active scaling adding pod churn, the namespace
held 508 events. Listing them, which the collector does every 2 s, took
736-6,091 ms. After clearing, the same call took 9-72 ms. Consequence: the
per-sample event list stays at one run's volume, and every event is still
archived, including between-run cleanup events that no collector saw. It also
removes at source the stale-HPA-event problem D036 had to filter. The Phase 8
invalid runs are retained and not re-scored. Phase 8's first matrix had passed
steady, ramp, flash and repeated_burst before its oscillatory slot hit the
same overruns.

## D039 — Emergency CPU threshold at saturation; breach response without ratchet
Decision:
1. The emergency CPU trigger moves from 90% to 180% of the pod CPU request,
   which is 90% of the 500m limit, where throttling begins.
2. On an SLO or CPU breach, the target is raised to at least ready + 1 replicas
   instead of max(ready + 1, previous + 1).
3. Phases 7 and 8 are re-run with the changed controller. The first Phase 7
   PASS (matrix 20260926T140612Z-73bd89ee) is kept as superseded evidence in
   `phase7-shadow-gate-20260926T140612Z-73bd89ee-superseded.json`.

Alternative: keep the controller frozen after the first shadow gate.

Reason: that shadow run exposed over-recommendation. In steady run
20260926T140612Z-c4dfbfa2, Kavach recommended 1 -> 6 pods between t = 38 s and
t = 68 s at 40 RPS while p95 stayed at 10 ms. Every step was
`REACTIVE_SLO_BREACH`, triggered only by CPU at 91-105% of request. Calibration
had measured 60 RPS/pod at 89% of request with p95 10.8 ms (D011), so 90% of
request is healthy operation, not saturation; tuned HPA targets 60% of request
and operates above 90% routinely. The previous + 1 term then compounded one
replica per breaching tick, because in SHADOW the recommendation never takes
effect, and in ACTIVE a scale-up still in flight would be stacked. Across the
eight shadow runs Kavach recommended about twice the HPA's replica-seconds.

Correcting this after shadow validation is what the shadow phase is for: it is
validation data, not the Phase 9 test set. The corrected controller must pass
shadow again before activation. No parameter was tuned on research runs.
Consequence: CPU emergency scale-up now responds to genuine saturation, and
SLO-latency and error breaches still trigger it unchanged. One observed model
characteristic is documented rather than tuned: the simulation-trained
forecaster ran about 20-25% high at steady 40 RPS (48-50 predicted), because in
its generated training families steady segments often precede bursts. Its
consequence (one extra replica whenever the forecast crosses a 50 RPS boundary)
is part of the evaluated system.

## D040 — Matrices wait for free host memory as well as mains power
Decision: before each matrix attempt, the pipeline waits until the host holds
mains power and at least 3 GB of available physical memory for the configured
interval. It logs `waiting_for_memory` while it waits. Every run's host
samples now include `available_memory_gb`, and the run summary records
`min_available_memory_gb`. Alternative: keep starting matrices whenever mains
is present. Reason: Phase 9 slice r1 aborted twice in 20 minutes
(20260926T172220Z-fe6b19cd, 20260926T173201Z-3ab8bb52) on the easiest slot,
steady/STATIC. The causes were a 40 s whole-cluster freeze, snapshot overruns
and drops against a healthy service, all while the host had 0.7-0.8 GB of
15.3 GB free and committed memory of 52.3 of 56 GB. Starting matrices under
paging only consumes the bounded attempts on runs certain to be invalid.
Consequence: this changes only when runs start, never how they are judged. The
memory the host actually had during each run is now part of its provenance, so
an examiner can check how any run's validity relates to resources.

## D041 — Single-threaded numeric libraries in experiment processes
Decision: `experiments/__init__.py` sets OMP_NUM_THREADS, OPENBLAS_NUM_THREADS
and MKL_NUM_THREADS to 1 (unless already set) before any module imports numpy,
scikit-learn or XGBoost. The D040 memory gate is lowered from 3.0 to 2.5 GB.
Alternative: accept the default of one thread pool per logical CPU. Reason:
measured private memory of the runner process fell from 430 MB to 75 MB, and
with the Kavach models loaded from 872 MB to 162 MB. Model predictions were
identical (tree inference is deterministic). Under the default, KAVACH runs
needed about 440 MB more host memory than the baselines. In slice r1 matrix
20260926T175540Z-bd27afcf, both KAVACH attempts froze at 0.62-0.65 GB free,
while STATIC and HPA_TUNED on the same block passed at 1.75-1.90 GB. That was
a resource penalty unrelated to control quality, so strategy-correlated
invalidity bore against Kavach. Overnight, with the user's normal desktop
load, the host peaked at 2.55 GB available and never reached the 3.0 GB gate.
Consequence: every run uses about 700 MB less host memory, and Kavach's
controller overhead drops to about 90 MB. The 2.5 GB gate plus the smaller
footprint keeps the Kavach runs' expected minimum above the level where
freezes occurred. Validity rules are unchanged.

## D042 — Restart window for outage samples widened (amends D037)
Decision: a sample with absent app telemetry is an outage observation when the
instrument is demonstrably working, and one of the following holds:
- no payment pod was scrapeable and none was ready; or
- a container restart is recorded between two samples before and one sample
  after it.

This also covers the fresh container's first sample, which is scraped (`up = 1`)
but has no request counters yet. Alternative: keep D037's plus-or-minus one
sample window. Reason: Phase 9 slice r1 matrix 20260927T174046Z-fc9eed8a
aborted at sustained_overload/HPA_TUNED. In both attempts
(20260927T185327Z-949c2624 and 20260927T185731Z-cf422e8a) the only invalid
samples were at liveness-probe restarts. One sample was scraped but empty of
request counters; in another, the restart counter had advanced one sample
earlier than the window looked. cAdvisor and Prometheus worked throughout.
Consequence: under the amended rule, all four retained sustained-overload
restart runs pass telemetry validation, and only the restart samples are
excused. A missing field with no restart nearby still invalidates the run.
Earlier runs are not re-scored.
