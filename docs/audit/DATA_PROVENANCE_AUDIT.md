# Data provenance audit

Audited 22 December 2026, 00:20–01:00 UTC, with the numbers updated when the campaign ended (01:47 UTC), against the running cluster `kavach-pay` (kind, one node) and the source at
commit `16a5784` plus uncommitted changes. Every number below can be reproduced with
[evidence/provenance.sql](evidence/provenance.sql).

## Verdict

**The forecasting models learn the demand placed on the payment application, not the activity of the laptop.**

- No host CPU, host memory or GPU value is collected anywhere. A search of all source for `psutil`, `nvidia`,
  `pynvml`, `gpu`, `node_exporter`, `node_cpu`, `loadavg` and similar found nothing outside two documentation lines.
- The forecasting features are built from one number only: requests arriving at the payment pods, weighted by their
  measured cost. Processor time, memory and latency are stored, but deliberately kept out of the features
  ([features.py](../../ai/src/kavach_ai/domain/features.py)), because they depend on how many pods were running.
- Arrivals counted by the pods match the requests the load client sent: **0.00%** difference for the payment service
  over 104 runs, **+6.92%** for the sign-in service. The excess is real traffic, explained [below](#offered-demand-against-processed-throughput).

The original prototype measured aggregate machine resources and trained on simulated data. Nothing of it is reused
([system audit of 15 December](system-audit.md)).

## The pipeline, traced through the code

| Step | Where | What happens |
|---|---|---|
| 1. A request reaches a pod | [middleware.py](../../backend/src/kavach_pay/presentation/middleware.py) | `meter.arrived()` counts it **before** any load shedding, so a refused request is still demand |
| 2. The request ends | [observations.py](../../backend/src/kavach_pay/infrastructure/monitoring/observations.py) | duration, endpoint and status go into a bounded buffer; the pod's own processor time is read with `time.process_time_ns()` |
| 3. Every 5 s Kavach reads every pod | [pods.py](../../ai/src/kavach_ai/infrastructure/telemetry/pods.py) | `GET :9000/observations?after=N`, each request counted exactly once; restarts and lost readings detected |
| 4. Container figures | [pods.py](../../ai/src/kavach_ai/infrastructure/telemetry/pods.py), [prometheus.yml](../../infrastructure/prometheus/prometheus.yml) | CPU throttling and working-set memory of the service's own containers (cAdvisor, filtered to namespace `kavach-pay`, pod-level aggregates dropped); database connection wait from the pods' histograms |
| 5. One window per service | [observe.py](../../ai/src/kavach_ai/application/use_cases/observe.py) | arrivals, answers, 4xx, 5xx, weighted demand, percentiles of the merged requests, endpoints, pods ready/starting/wanted |
| 6. Stored with its run | [store.py](../../ai/src/kavach_ai/infrastructure/persistence/store.py) | `kavach.windows`, tagged with the experiment run active at that moment, or a pause |
| 7. Training data | `Store.training_windows` | only complete windows (nothing lost, every ready pod read) of **valid collection runs**; capacity, comparison and pause windows never |
| 8. Split | [dataset.py](../../ai/src/kavach_ai/application/dataset.py) | whole runs, by time: oldest 70% train, next 15% choose settings, newest 15% test; examples built inside one part and cut at gaps |
| 9. Features and target | [features.py](../../ai/src/kavach_ai/domain/features.py) | 20 features of demand (level, 8 lags, 9 summaries of the last 3 minutes, refused share, endpoint concentration), divided by the recent mean; target is the change in demand 20 s ahead |
| 10. Forecast, decision, scaling | [control.py](../../ai/src/kavach_ai/application/use_cases/control.py), [decision.py](../../ai/src/kavach_ai/domain/policies/decision.py) | only a promoted, still-trusted model may add pods; demand now always counts |

## Every metric, classified

| Metric | Level | Source | Used for |
|---|---|---|---|
| Arrivals per endpoint | Endpoint | pod's request meter | **forecast target and features** |
| Weighted demand (standard requests/s) | Application | arrivals × measured cost weights | **forecast target and features**; replica formula |
| Refused share (4xx), top-endpoint share | Endpoint | request meter | forecast features; anomaly features |
| Completed requests, 4xx, 5xx | Application | request meter | error ratios, dashboard, run validity |
| Duration of every request → P50/P95/P99 | Application | request meter, merged across pods | latency objective, controller safety (`slow`), evaluation |
| Processor time of the service's processes | Container | `time.process_time_ns()` in each pod | controller safety (`cpu_share`), cost of a run |
| CPU throttling | Container | cAdvisor `container_cpu_cfs_*` | dashboard, diagnostics |
| Working-set memory | Container | cAdvisor | dashboard, diagnostics |
| Pods ready, starting, wanted; time to ready | Kubernetes pod | Kubernetes API | replica state, scaling outcomes, horizon |
| Database connection wait | Database (seen from the pods) | `db_wait_seconds` histogram | controller safety (`database_is_the_limit`), dashboard |
| Host CPU, host memory, GPU | Host | **not collected** | – |

Container processor time and latency are used to judge safety and to evaluate runs, never as forecasting features.
They change with the number of pods, so a model trained on them would learn earlier scaling decisions instead of
customers.

## What a training row holds

| Required | Present | Where |
|---|---|---|
| Timestamp | yes | `windows.ended_at`, 5 s steps |
| Experiment run | yes | `windows.run_id` → `runs` with name, family, plan, validity and reason |
| Service | yes | `windows.service` |
| Application version | yes | `runs.plan.commit`: the git commit, marked `-with-changes` when the tree was not clean |
| Incoming request rate | yes | `arrivals / seconds` and weighted `load` |
| Completed request rate | yes | `completed / seconds` |
| Endpoint distribution | yes | `windows.endpoints` (raw counts, so demand can be re-weighted later) |
| Payment and sign-in request rates | yes | from the endpoint counts of each service |
| Workload history | yes | features use the last 3 minutes |
| Refusal and error ratios | yes | `refused`, `failed` |
| Container measurements | yes | `cpu`, `throttled`, `memory`, `db_wait_ms` |
| Replica state | yes | `ready`, `starting`, `wanted` |
| Data quality | yes | `lost`, `unread`, run `valid` and `reason`, client lateness in `runs.result` |
| Machine and container size | **from now on** | added to every run manifest on 22 December ([runner.py](../../experiments/src/experiments/runner.py)); runs before that rely on the [limitations](../limitations.md) |

## Offered demand against processed throughput

Arrivals are counted when a request reaches the application, before it can be refused for overload. A pod that is
overloaded therefore still shows the demand it received. The load client sends at planned moments whether or not
earlier requests were answered (open loop), and records every request.

| Service | Valid runs | Requests sent by the client | Counted by the pods | Difference | Range per run | No answer at all |
|---|---|---|---|---|---|---|
| backend-payments | 104 | 464,786 | 464,806 | **0.00%** | −0.39% to +0.84% | 228 (0.05%) |
| backend-auth | 104 | 530,558 | 567,266 | **+6.92%** | +3.12% to +14.60% | 802 (0.15%) |

The sign-in service counts more because the experiment client keeps its 210 scripted sessions alive in the background
(`keep_signed_in`, `POST /v1/auth/refresh`). Those requests are real and processed, but they are not in the planned
request list. The forecast target is what the pods counted, which includes them.

Two limits remain. A request that never reaches a pod (0.05% and 0.15% above) is not counted. Under saturation, a
request can wait in the server's queue before it is counted, which slightly smooths the five-second curve.

## What exists

| Data | Windows (both services) | Runs | Status |
|---|---|---|---|
| Valid collection runs, 20–22 December, with PINs | 25,203 | 104 | **training data** |
| Invalid collection runs | 5,615 | 26 | kept, never trained on; reason stored per run |
| Collection runs of 15 December, before the PIN | (in the invalid row) | 9 | kept as `…-before-pin`; two were valid but measured a cheaper system |
| Capacity, cost, pod start and agreement runs | 8,462 | 244 | measurement only |
| Pauses: idle time, browser checks, campaign gaps, deployment | 96,326 | 19 | never training data |
| Without any run | 0 | – | – |

Per service, the training data is about 12,600 windows: 17.5 hours of five-second windows, every family present
11 or 12 times, up to 7 sign-in pods and 5 payment pods. The breakdown by family is query 3 of the evidence file.

Endpoint coverage: 99.99% of training arrivals come from endpoints with a measured weight. Only 38 requests
(preparation top-ups and shop setup) counted at the default weight of 1.

## Interruptions during the campaign

**17 of the campaign's 121 runs were invalid**, all for the same reason: the load client sent its requests more than
100 ms late (99th percentile; from 129 ms to 37.9 s). The client, not the platform, was then the bottleneck, so the
run says nothing about the platform. Each was repeated until it was valid. Invalid runs by kind of demand: flash
crowd 5, spike 5, probing attack 4, recurring 3. Two of the 17 are the sleeps below. The reasons are in the saved
[campaign log](../../data/results/logs/collect-20261220T1936Z-20261222T0146Z.log).

**The laptop slept twice on 21 December, and between the two it ran on battery.** The Windows system log
(Kernel-Power events 105 and 42) gives the order and the reasons:

| UTC | Event |
|---|---|
| 04:15:37 | mains power lost |
| 04:15:42 | sleep, reason "Button or Lid" |
| 11:30:38 | woken by the power button, still on battery; the campaign went on |
| 12:46:47 | hibernation, reason "Battery" |
| 15:17:28 | mains power back (battery empty); woken |
| 18:01:43–18:01:55 | mains power lost for 12 s |

Idle sleep was not the cause: when checked on 22 December, sleep after idle was off on mains and on battery. During
the sleeps everything stopped at once: the cluster, the controller and the load client. No window was stored for
either service during those times (gaps of 7 h 15 min and 2 h 31 min). The two runs in progress,
`collect-006-attack_probing-1` (run 322) and `collect-007-flash_crowd-1` (run 329), were marked invalid by the
client's lateness check and repeated. No valid run contains a sleep. The campaign took about 30 hours partly
because of these 9 h 46 min.

**Six valid runs were measured partly or wholly on battery**: 323 and 325–328 (11:37–12:38 UTC) wholly, and 346
for 12 s. On battery the processor limits differ (highest state 100% instead of 99%, so turbo is possible; lowest
5% instead of 80%), so latency and processor use in those runs may differ from the rest. The demand they record is
set by the load client and is not affected, and training learns demand. The runs stay as recorded; from the tuning
campaign on, such runs are invalid ([protocol deviation 15](../experiments/protocol.md#deviations)). Whether
leaving them out changes the forecasts is not yet checked.

**Other programs.** Razer Cortex was open for the whole collection (started at 18:15 UTC on 20 December, before the
campaign); on 20 December it had once used about 1.4 processor cores. It runs with administrator rights and could
not be closed from this audit's shell. Chrome and Teams were also open throughout. Their use during the runs was
not recorded.

**Short gaps.** Inside valid collection runs, 6 windows per service are missing in 4 runs: 45 s (auth) and 50 s
(payments) in all, at most 19.5 s at once, out of about 63,000 s. In those rounds the controller stored no window;
why is not recorded. Examples are never built across a gap, so a gap shortens a run's examples but does not distort
them.

**No inflated windows.** The largest window of a valid run holds 504 arrivals (auth) and 311 (payments). The only
implausible window ever stored, 108,451 arrivals at 01:58:58 UTC on 22 December, came from a controller restart after
the campaign. It lies in pause run 393 and is marked incomplete. The cause is fixed (protocol deviation 14).

**Before the tuning campaign (22 December, 10:06 UTC)** the laptop was on mains power and sleep after idle was off.
Closing the lid on mains power was set to do nothing (it was "sleep"; on battery it still sleeps). Windows Update
could not be paused without administrator rights, so protocol deviation 15 handles it instead. The laptop must stay
plugged in and its power button untouched until a campaign ends.

## Correction made during this audit

**Finding.** 20 windows (10 per service, 19:36:16–19:37:01 UTC on 20 December) had no run, so they counted as
ordinary customer demand. They held the experiment client's preparation: 210 sandbox sign-ins and 173 wallet top-ups,
sent after `close_interrupted()` and before the campaign opened its pause. They yield no training example, but they
would have vetoed every model of the campaign: training would have reported `validate_lacks_organic` and
`test_lacks_organic`, because that "family" existed only in the training part.

**Relabelled** at 00:41 UTC on 22 December, in one transaction. Nothing was deleted:

```sql
INSERT INTO kavach.runs (name, purpose, family, strategy, plan, started_at, finished_at, valid, reason)
VALUES ('campaign-preparation-pause-20261220T193614', 'comparison', 'pause', '-', '{"origin": "relabelled"}',
        '2026-12-20 19:36:14.443+00', '2026-12-20 19:37:02.540+00', false, 'marks preparation traffic ...');
UPDATE kavach.windows SET run_id = 386 WHERE run_id IS NULL
  AND ended_at > '2026-12-20 19:36:14.443+00' AND ended_at < '2026-12-20 19:37:02.541+00';  -- 20 rows
```

To undo: `UPDATE kavach.windows SET run_id = NULL WHERE run_id = 386; DELETE FROM kavach.runs WHERE id = 386;`

**Root causes fixed in code** (protocol deviations 9 and 10):

1. The experiment client now marks its whole session as a pause, so preparation, renewals and the gaps between runs
   can never be stored as customer demand ([__main__.py](../../experiments/src/experiments/__main__.py)).
2. Whether a family is "missing" from a part is now judged on training examples, not on windows. A stretch too short
   to give a single example can no longer veto a model ([dataset.py](../../ai/src/kavach_ai/application/dataset.py)).

## After the campaign

Training uses windows of valid collection runs and, outside runs, windows in which something arrived (`TRAINABLE` in
[store.py](../../ai/src/kavach_ai/infrastructure/persistence/store.py)). From the end of the campaign (01:46:40 UTC on
22 December) to 03:38 UTC no window qualifies. The audit's deployments, browser checks and demo all ran inside runs
that never teach, and the 391 windows outside any run had no arrivals.

| Run | What it marks | Windows | With arrivals |
|---|---|---|---|
| 393 | deployment of the fixed trainer (holds the 108,451-arrival window) | 354 | 8 |
| 394 | browser checks and deployments of the audit | 1,069 | 148 |
| 395 | the experiment client's demo session | 304 | 9 |
| 396 | the client's pause before the demo | 78 | 2 |
| 397 | the ACTIVE demo: purpose `capacity`, valid, not training data | 242 | 166 |
| 398 | deployment of the scaling-attribution fix | 119 | 0 |

## The tuning campaign

Tuning runs are comparison runs and never train. Protocol deviation 15 was applied to runs 401–419 on 23 December from
the Windows System log (Kernel-Power, WindowsUpdateClient):

| Time (UTC) | Event | Run affected |
|---|---|---|
| 22 Dec 11:43:39–11:43:56 | Windows Update downloaded and installed a Microsoft Defender security intelligence update (KB2267602) | 407 ended 44 s earlier: invalid by deviation 15 |
| 22 Dec 13:50:23 | mains power lost | 418 measuring |
| 22 Dec 13:50:58 | sleep, "Button or Lid" | 418: the runner voided it (client late by 30 s); the reason now names the sleep too |
| 23 Dec 01:30:48 | woken, on battery; mains back at 01:33:05 | none: the campaign started run 419 at 01:44 |
| 23 Dec 01:53:07 | Windows Update downloaded five updates | none: the campaign had been stopped |

After the wake the cluster was starved. The Kubernetes API failed TLS handshakes until about 01:46; the payment and
sign-in containers were killed after failed health checks (01:43:58 and 01:45:59); the health checks of the controller,
Prometheus and the website timed out; and at about 01:52 etcd timed out an HPA update. A VMware virtual machine had been
running on the laptop since 01:33 (about 27% of the processor at 01:46, 0.6 GB of memory free). The campaign was stopped
at 01:48, before the result of run 419 was read; 419 is recorded as interrupted. No other tuning run is affected: 15
of 401–419 are valid.

Stopping showed two faults, both corrected (system audit finding 15). The stopped run kept its name, so it would have
counted as one of the three attempts; it is now `…-2-interrupted-419`. And its last requests, 4 sign-ins and 37
payment requests in the 2 windows ending at 01:48:45.7, had no run, so they counted as customers. They are now filed
under run 419. No other window in the database was outside a run and had arrivals.

On 23 December tuning was started twice more, under a watcher (below), and the watcher stopped it both times before a
run finished. A stopped run is renamed `-interrupted-` and does not use up an attempt; its pauses (420–421, 423–424)
closed with it, and no window outside a run had arrivals.

| Time (UTC) | Event | Runs |
|---|---|---|
| 10:34:01–10:35:05 | `scripts/cluster.py` was run from outside this audit: the migration jobs again and a restart of all seven deployments. Images, settings, capacity values and models stayed the same | none running |
| 13:01:35–13:01:50 | Defender security intelligence 1.467.120.0 → 1.467.135.0, installed on purpose before the start so that it could not land during a run (deviation 15) | none running |
| 13:12:18–13:13:21 | Stopped by the watcher: a Next.js build of another project and a Claude session used 1.6–1.9 cores | 422 interrupted after 63 s |
| 14:44:50–14:51:20 | Stopped by the watcher: Brave (up to 3.7 cores while the run was prepared), then Defender and others at 2.4–2.7 cores | 425 interrupted after 6½ min |
| 15:30:23 | Unplugged; asleep from 15:30:32 to 17:30:38 | none running |

The watcher reads, once a minute, the processor time of every program except Docker, WSL and the cluster from the
Windows performance counters, so protected ones such as Defender count too. It starts the campaign after three minutes
in a row under 0.8 cores on mains power, and stops it on mains loss, a restart of the deployments, more than 1.5 cores
for two minutes, or more than 0.8 cores for five. Windows' own jobs (telemetry, Defender, services) pass 0.8 cores for
one to four minutes several times an hour, as they did during all earlier runs. Its log is kept with the results
([watcher log](../../data/results/logs/tune-watch-20261223.log)).

## How the data was made, plainly

Every row is a measurement of the running platform. Scripted customers send real HTTP requests to the real services:
passwords and MPINs are really hashed with Argon2id, money is really booked in the PostgreSQL ledger, pods are really
started by Kubernetes. No row is generated, copied or simulated, and no public dataset is used.

What *is* designed is when the customers come and what they do. Nine families of demand (steady, day, ramp, spike,
flash crowd, recurring, oscillating, credential attack, probing) fix the request rate of every second
([workloads.py](../../experiments/src/experiments/workloads.py)), and a fixed mix decides which action each customer
takes. The thesis must say this: the models learn controlled, realistic demand shapes, not the behaviour of real
people.

## Limits of generality

- **One laptop.** Costs and capacity were measured on one machine at a fixed processor speed (turbo off). They are
  calibration for this environment, not general facts. The forecast itself is scale-free: features are divided by
  the recent mean, and raw endpoint counts are kept so demand can be re-weighted elsewhere.
- **One container size.** Every pod had a 0.5-core limit. Other sizes need new capacity measurements.
- **Scripted mix.** Registration, MPIN changes, code reading, counter payments and refunds are not in the mix, so the
  models have never seen demand made of them.
- **Hardware independence was not tested.** No second machine or container size was measured. One laptop does not
  establish production-level generality.
