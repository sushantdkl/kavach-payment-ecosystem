# Progress

| Part | State |
|---|---|
| Research, architecture, decisions | Done. Supervisor's review and the ethics answer are open |
| Payment platform, website, ledger | Done and tested |
| Kavach AI | Measurement, control and retraining run on the cluster. Forecasts trained on the collection were rejected by the frozen rule; the unusual-workload detectors are in use. Audit of 22 December: [system audit](audit/SYSTEM_AUDIT.md) |
| Docker, Kubernetes, Prometheus | Running |
| Endpoint costs | Measured with MPIN, 20 December |
| Capacity, pod start, agreement with Prometheus | Measured with MPIN, 20 December |
| Training data | 104 valid collection runs, 20–22 December: 25,203 windows ([provenance](audit/DATA_PROVENANCE_AUDIT.md)) |
| Offline studies | Done 22 December: forecasting at 5–60 s, headroom replay, retraining ([results](audit/ML_TRAINING_STATUS.md#offline-study-of-the-collection)) |
| Tuning, comparison, components | Tuning: 15 of 24 runs valid, 9 left (about 2 hours). On 23 December the watcher stopped two restarts because other programs were busy (runs 422 and 425 interrupted, not counted); it runs when the laptop is plugged in and idle. Comparison and components after it, with the protocol's 5 blocks, when the user says, by the frozen [protocol](experiments/protocol.md) |

## Journal

### 2026-12-15, research

- **The gap claim of the proposal is false.** Three Ant Group systems autoscale Alipay. The gap was rewritten around open,
  component-level evidence.
- BACC, a 2026 preprint, already sets margins by adaptive conformal inference. Adaptive headroom became a tested part, not
  an invention.
- 5% and 10% headroom choose different pods for only 18% of demand levels at six pods.
- Three payment-autoscaling items were left out because their peer review could not be confirmed.

### 2026-12-15, building

- The first backend mixed HTTP, rules and SQL. It was rebuilt in layers, and a test now keeps it so.
- **Counting requests misled the first decisions**, because a sign-in costs eight times a balance check. Demand became
  *standard requests* ([ADR 0011](adr/0011-weighted-demand.md)).
- Prometheus' scraping was too slow for decisions every five seconds. Kavach reads the pods itself
  ([ADR 0012](adr/0012-read-pods-directly.md)).
- The first cost of signing out was 0.05 ms, which is impossible. The cost of 907 sign-ins had been subtracted. Accounts
  and sessions are now prepared before the run.
- Compiling on the same computer during a run made the client late. The run was marked invalid and repeated.
- **Everything froze for seconds under load.** Memory, disk, database and single programs were ruled out one by one.
  Windows' counters then showed the processor falling from about 171% to 19% of its 2.1 GHz base speed. The collection
  was stopped. Its first runs were already marked invalid, because the client was late.
- **Turbo was switched off.** A limit of 99% changed nothing on this processor; the boost mode setting did. In a test of
  ten minutes with both services the speed stayed at 98.8% of 2.1 GHz and the client's P99 delay was 10 ms instead of
  over 2,000 ms. One pause of about two seconds remained. Costs, capacity, pod start and agreement are measured again,
  because the first values belong to another speed. Those are kept in `data/results/full-speed`.

### 2026-12-15, measured at base speed

| | Sign-in service | Payment service |
|---|---|---|
| Highest safe rate of one pod, three repeats | 5.8, 7.7, 6.5 per second | 22.1, 22.1, 26.2 per second |
| Planned rate (80% of the median) | 5.2 | 17.7 |
| Pod start, median and slowest of 20 | 8.4 s, 11.5 s | 8.4 to 9.2 s, 10.3 s |
| P95, ours and Prometheus | 208.5 and 201.9 ms | 103.3 and 99.7 ms |
| P99, ours and Prometheus | 382.5 and 322.1 ms | 282.9 and 269.2 ms |

- One of 32 runs was invalid and repeated. The processor kept its speed in all readings.
- Prometheus differs most at P99 of the sign-in service, by 16%. It estimates inside buckets; we keep each duration.
- A pod now starts too slowly for a forecast of 15 s, so the horizon became 20 s.
- At low load the sign-in service already needs about 240 ms at P95, because of its password hash. Its objective of
  300 ms leaves little room. It was fixed earlier and stays.
- **The ledger check would have stopped working.** It took 7 s with 175,000 entries and requests end after 10 s. A browser
  test found it. This one request may now take two minutes. All entries agreed.
- All 13 browser tests pass against the cluster, and the new parts of the dashboard were looked at.

### 2026-12-16

- The website crashed for the owner. An old API from before the restructuring still held port 8000 and sent no
  permissions. It was stopped, and the website now names the problem when the versions differ.
- Passwords need 6 characters instead of 15, at the owner's request. The cost of that is in
  [ADR 0005](adr/0005-authentication.md).
- The laptop ran on battery from 22:05, at 88% of its base speed. The collection was paused until it had power again.

### 16 December 2026, product verification

- Updated the public site, security, wallet, shop, staff and AI portals. [Start here](design/user-flows.md).
- Verified the local build with 17 Edge tests and a separate accessibility sample. Two PostgreSQL backups were restored and checked. See [test evidence](audit/functionality-verification.md).
- Retested the model loader and training jobs on recorded data. Both candidates lost to the latest-value rule. Formal comparisons remain pending.
- Prepared a [separate thesis review copy](thesis/report/README.md) including the revised screens and remaining author tasks.
- Deployed all three images to the existing cluster and completed both migrations. The same 17 Edge tests passed on port 8080. All five Prometheus targets reported up. Both controllers remained in Shadow mode. The formal post-MPIN runs remain paused on battery power.

### 2026-12-20, before the new measurements

- 83,260 readings of an idle platform and of browser checks had no label, so the trainer used them. All 57 models it made
  were rejected. The readings were kept and labelled `idle-and-browser-checks-pause-20261220`; training skips them.
- A working check with PINs sent 828 requests and all were answered. It is not a measurement: Razer Cortex and a virtual
  machine used about 1.4 processor cores each.
- The readiness test under saturation failed on the busy computer and passed twice on a quieter one.

### 2026-12-20, costs with PINs

Processor time per request at base speed: sign-in 77.3 ms, transfer 63.4 ms, payment 63.8 ms, payment request 12.8 ms, all
others 7 to 9 ms. A transfer cost 16.3 ms before the PIN. All ten runs were valid. A browser was open at times, which can
affect latency but hardly the processor time counted for a pod.

### 2026-12-20, capacity, pod start and agreement with PINs

Other programs used about half a processor core during this time.

| | Sign-in service | Payment service |
|---|---|---|
| Finished repeats | 12 | 9 |
| Highest rate of one pod that kept 300 ms: lowest, median, highest | 0, 7.7, 9.9 per second | 0, 6.8, 8.8 per second |
| Planned rate (80% of the median) | 6.1 | 5.5 |
| Pod start, quiet: median and slowest of 10 | 8.1 s, 10.4 s | 6.2 s, 8.3 s |
| Pod start, busy: median and slowest of 10 | 7.3 s, 8.2 s | 7.4 s, 9.3 s |
| P95 of the same requests, ours and Prometheus | 162.5 ms, 160.2 ms | 201.2 ms, 198.9 ms |
| P99 of the same requests, ours and Prometheus | 288.6 ms, 295.4 ms | 315.3 ms, 338.6 ms |

- **The job restarted three times and almost gave a wrong result.** Twice, a repeat failed at its lowest rate. The program
  refused that result, stopped, and Kubernetes started it again, so it measured until a set had no bad repeat. The last set
  alone would give 7.9 and 7.0. All finished repeats are used instead
  ([calculation](experiments/analysis/capacity_repeats_20261220.py)). A bad repeat now counts and is not measured anew.
- The third restart followed a pause of about five seconds in the database of Kubernetes. The experiments now wait up to
  38 seconds for an answer and write the reason of a crash to their disk.
- **The same pause stopped the HPA for about 30 seconds**, because its process lost its lease and restarted. That would have
  been unfair to the HPA. One node needs no lease, so it was switched off in this cluster. `kind.yaml` has the same setting
  for new clusters; it has not been tried on one yet.
- Before the PIN, a payment pod was planned with 17.7 requests per second.
- The repeats differ much. Capacity on one laptop is uncertain, and comparisons must use the same plans in random order.
- The slowest pod start was 10.4 s, so the horizon of 20 s stays.

### 2026-12-22, collection, audit and first training on it

- **Collection.** 121 runs from 20 December 19:37 to 22 December 01:46 UTC: 104 valid, 17 invalid because the load
  client fell behind (each repeated). The laptop slept twice on 21 December; both runs in progress were caught by the
  same check. Details in the [provenance audit](audit/DATA_PROVENANCE_AUDIT.md#interruptions-during-the-campaign).
- **Audit.** Code, cluster, databases and tests were checked against the audit brief: [system](audit/SYSTEM_AUDIT.md),
  [provenance](audit/DATA_PROVENANCE_AUDIT.md), [payment API](audit/API_AUDIT.md),
  [training](audit/ML_TRAINING_STATUS.md), [interface](audit/UI_UX_AUDIT.md), [what is left](audit/REMAINING_TASKS.md).
  No laptop processor, memory or GPU value is collected or forecast. No defect in money handling was found.
- **Corrected**: idle windows no longer count as demand (deviation 12); the wallet history reads only its own entries
  (deviation 13); a pod running before the controller started is no longer counted from its start (deviation 14);
  charts leave out incomplete windows and no longer shade pauses as planned workload; the models page says why
  training waits and words its reasons plainly.
- **First training on the collection**, started by the trainer itself at 02:02 UTC. Random Forest's error was 16.5%
  (sign-in) and 10.1% (payments) below EWMA, the best simple rule, but more than 5% worse on slow "day" demand, so the
  rule fixed on 15 December rejected both. The detectors passed and are in use ([training status](audit/ML_TRAINING_STATUS.md)).
- **Kavach scaled real pods in ACTIVE mode for the first time** (`demo`, run 397, payments, flash crowd, 03:04–03:14
  UTC): 11 applied changes, each matched by Kubernetes' own events, up to 6 pods, new pods ready in 7 to 11 s. All
  6,551 requests were answered (P95 178 ms); 7 of 120 windows missed 300 ms while new pods started. Every decision
  said `no_trusted_forecast`: this was reactive scaling, not predictive.
- A recorded pod change no longer names a SHADOW decision that happened to precede it (system audit finding 14).
  Deployed at 03:33 UTC inside pause run 398; the restart stored no inflated window.
- No window since the campaign ended can train a model: every deployment, browser check and the demo ran inside runs
  that never teach ([provenance audit](audit/DATA_PROVENANCE_AUDIT.md#after-the-campaign)).
- **Offline study** (12 min, no load): Random Forest beats EWMA on average at every horizon from 5 to 60 s (7–19%), but at all but one some kind of demand is more than 5% worse. Retraining as data arrives beat a model trained once in all 8 later blocks. Results in `data/results/studies/`; runs, models and trainings exported to `data/results/`.
- **Tests**, run after the last change to their code: AI 124 passed (03:20 UTC), experiments 40 (03:36), backend 176
  (02:08), website 27 unit tests (02:56). The 17 browser tests passed on the cluster at 02:49; after the last website
  change (02:53) only the test that opens every page was run again, and it passed.
- Nothing was committed. The code changes are also saved as a patch on commit 16a5784:
  `data/results/code/audit-20261222-on-16a5784.patch` (27 files; documents and data are not in it).

### 2026-12-22, tuning started

- **Why the laptop slept during the collection**: not idle sleep, which was already off. The log says "Button or Lid"
  5 s after mains power was lost, then "Battery". In between, five valid runs (323, 325–328) ran wholly on battery
  and run 346 for 12 s; on battery turbo is possible. They stay as recorded and are named in the
  [provenance audit](audit/DATA_PROVENANCE_AUDIT.md#interruptions-during-the-campaign).
- At 08:19 UTC, with no traffic, a backend pod was unready for 25 s and the HPA started pods, 86 s before Windows
  logged a burst of update downloads. Outside every run, so no data was affected.
- **Protocol deviation 15**, written before tuning: a run on battery, across a sleep or during a Windows update is
  invalid and repeated. Closing the lid on mains now does nothing. Razer Cortex runs with administrator rights and
  could not be closed.
- **Tuning** (`start tune`) started at 10:08 UTC with code `16a5784-with-changes`, saved as
  `data/results/code/tune-20261222-on-16a5784.patch`. First run: `tune-backend-auth-01-flash_crowd-hpa-350-1` (401).

### 2026-12-23, tuning stopped after a sleep

- **The laptop slept again**: mains power was lost at 13:50:23 UTC on 22 December and the log says "Button or Lid"
  35 s later. It slept until 01:30:48. Run 418 was measuring; the runner voided it (client late by 30 s).
- After the wake, the Kubernetes API failed TLS handshakes until about 01:46, and a VMware virtual machine started at
  01:33. The campaign had started the repeat of 418 (run 419) at 01:44; it was **stopped at 01:48**, before its
  result was read. Windows downloaded five updates at 01:53, after the stop.
- **Deviation 15 applied** to runs 401–419: run 407 is invalid, because a Defender security intelligence update was
  downloaded and installed 44 s after it ended. No other run is affected
  ([provenance audit](audit/DATA_PROVENANCE_AUDIT.md#the-tuning-campaign)).
- While 419 ran, the payment and sign-in containers were killed after failed health checks, and etcd timed out an
  HPA update at about 01:52 ([provenance audit](audit/DATA_PROVENANCE_AUDIT.md#the-tuning-campaign)).
- **Two faults of stopping fixed** (system audit finding 15): a stopped run kept its name, so it counted as one of
  the three attempts, and its last requests (41, in 2 windows) were stored outside every run as customers. The
  runner now renames a stopped run as a restart does, and closes runs and pauses only after the last window. Run 419
  and its 2 windows were corrected by hand. Experiments tests: 42 passed (02:04 UTC); its two new tests fail
  without it.
- Tuning varies only the HPA target; the task list had said it tunes Kavach, and now says so correctly.
- **State**: 15 of 24 tuning runs valid. Left: the second attempt of `backend-auth` ramp at 250m, the four
  `backend-payments` ramp runs (300m on its second attempt) and its four recurring runs, about 2 hours. Code for
  them: `data/results/code/tune-resume-20261223-on-16a5784.patch`; it differs from the first only in the runner
  and its test.

### 2026-12-23, tuning held up by a busy laptop

- At 10:34 UTC `scripts/cluster.py` was run from outside this audit: all seven deployments restarted, with the same
  images, settings, capacity values and models, and no traffic outside a run. The remaining tuning stays comparable.
- Defender's pending security update was installed at 13:01 UTC, before the restart, so it could not land in a run.
- Tuning now runs under a watcher that reads, once a minute, the processor time of every program outside Docker, WSL
  and the cluster, and stops the campaign on mains loss, a redeploy, more than 1.5 cores for two minutes or more than
  0.8 for five. It stopped both restarts: at 13:13 UTC (another project's build, run 422 after 63 s) and at 14:51
  UTC (Brave, then Defender, run 425 after 6½ min). Both are renamed `-interrupted-`; neither uses up an attempt.
  At 15:30 the laptop was unplugged and slept until 17:30. 15 of 24 tuning runs are valid; 9 are left.
- The owner keeps the protocol's 5 blocks for the comparison and the component study (3 blocks, about 26 instead of
  44 hours, were offered) and will say when they start.
- Backend: `test_only_the_whole_ledger_may_take_longer` failed in 4 of 8 runs because registering and signing in
  (two Argon2id hashes, 0.15 to 0.26 s each on this laptop) ran into its 0.2 s limit. The limit is now 2 s and the
  slow ledger check takes 2.5 s: 5 of 5 passed, and it still fails when the ledger's exemption is switched off.
- Interface (U7): `npm run demo:https` ([script](../scripts/https-demo.mjs)) serves the deployed site over HTTPS to
  phones on the same network, with a self-signed certificate kept in `data/tls`. Written but not yet tried: it
  exposes the site to the network, so it waits for the owner's go-ahead.
- Thesis sources: the objective is 300 ms for both services (deviation 5), the forecast result is in the summary,
  and the table of missing results is current. The measurement chapter still shows 15 December; the pod-start and
  agreement checks of 20 December are on the experiments disk, which `export` does not copy yet.
