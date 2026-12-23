# System audit

Audited on 22 December 2026 against the source (commit `16a5784` plus the uncommitted changes listed in
[progress](../progress.md)), the running kind cluster `kavach-pay`, both databases, the pod logs and the test suites.
Earlier reports were not trusted. Each claim below was checked again against the code, the cluster or the database.

Status words: **Working** means seen running, with evidence. **Not demonstrated** means the code exists but has not
been shown to work on the real system. **Removed** means deleted and checked.

Detailed reports: [data provenance](DATA_PROVENANCE_AUDIT.md) · [payment API](API_AUDIT.md) ·
[training status](ML_TRAINING_STATUS.md) · [interface](UI_UX_AUDIT.md) · [what is left](REMAINING_TASKS.md).

## Verdict

| Question | Answer |
|---|---|
| Does Kavach forecast the laptop's CPU, RAM or GPU? | **No.** No host or GPU value is collected anywhere. The forecast features hold only the weighted demand arriving at the payment pods ([provenance](DATA_PROVENANCE_AUDIT.md#verdict)) |
| Is the training data genuine? | **Yes.** Every window is a measurement of the running platform under scripted customers. Nothing is generated. 25,203 valid windows from 104 collection runs, 20–22 December |
| Is money handled correctly? | **No defect found.** Balances change only through a database trigger; entries must sum to zero; refunds cannot exceed the payment, even when two arrive at once ([API audit](API_AUDIT.md)) |
| Has a model been trained? | **Yes, and none is used for forecasting.** On the collection, the trainer started by itself at 02:02 UTC on 22 December. Random Forest's error was 16.5% (sign-in) and 10.1% (payments) below the best simple rule, EWMA, but it was more than 5% worse on slow "day" demand (and on credential attacks for payments), so the rule fixed on 15 December rejected both models. The unusual-workload detectors passed and are in use. The 57 models before the campaign were all rejected too ([training status](ML_TRAINING_STATUS.md)) |
| Has predictive scaling been shown? | **Not demonstrated.** No forecast is trusted, so Kavach can only react. All 132,851 decisions of the campaign were made in SHADOW mode, and all 121 of the ACTIVE demo said `no_trusted_forecast` |
| Do real pods start? | **Yes, also when Kavach decides.** In the ACTIVE demo (run 397, payments, flash crowd, 03:04–03:14 UTC on 22 December) Kavach applied 11 changes, each matched by a scaling event of Kubernetes itself, and went up to 6 pods. 5 new pods were measured from creation to ready in 7 to 11 s (median 8 s). All 6,551 requests were answered, P95 178 ms; 7 of 120 five-second windows missed the 300 ms objective, at the onset of the crowd while new pods were starting. Under the HPA baseline of the campaign: 1,231 replica changes, 501 new pods (median 9 s sign-in, 10 s payments) |

## Components

| Component | Status | Evidence | Gap |
|---|---|---|---|
| Sign-in, MPIN, wallet, transfers, QR, shops, checkout, refunds, ledger | Working | backend tests on PostgreSQL 17; database constraints listed in the [API audit](API_AUDIT.md) | Registration reveals whether an email exists (known, accepted) |
| Request meter in every payment pod | Working | pods counted 464,806 payment requests against 464,786 sent (0.00%) | A request that never reaches a pod is not counted (0.05%) |
| Container figures (throttling, memory) | Working | cAdvisor through Prometheus, namespace-filtered | – |
| Five-second windows | Working | `kavach.windows`, 2 services, every window tagged with its run | – |
| Training data | Working | only complete windows of valid collection runs, and ordinary operation in which something arrived | – |
| Forecast training (3 simple rules, Random Forest, XGBoost) | Working | 67 trainings since 15 December, every one recorded; models 58 and 60 on the collection | No model has passed the promotion rule yet |
| Unusual-workload detector (Isolation Forest, robust distance) | Working | models 59 (Isolation Forest, sign-in) and 61 (robust distance, payments) in use since 22 December | On the test part the sign-in detector finds only 37% of planned unusual windows |
| Automatic retraining | Working | trigger, wait-while-measuring and promotion rules exercised by tests and by 67 real trainings; trainings 66 and 67 started by themselves after the campaign | Its waiting was invisible until this audit; now shown on the models page |
| Controller OFF / SHADOW / ACTIVE | Working | 132,851 SHADOW decisions in the campaign; 121 ACTIVE decisions in the demo, 11 applied | ACTIVE was shown once, reactively, for one service and one plan |
| Guard against a second autoscaler | Working in tests | `test_never_fights_another_autoscaler`; strategies delete the HPA before Kavach takes over | – |
| Pod start measurement | Working | `kavach.scalings`: 501 pods measured to ready | – |
| Dashboard instead of Grafana | Working | service pages, models, runs, changes; charts read from the AI API | See the [interface audit](UI_UX_AUDIT.md) |
| Prometheus | Working | kept: it scrapes cAdvisor and the pods | – |
| Grafana | Removed | before this audit; no deployment, service or secret | – |
| pgAdmin | Removed | 22 December: Compose service and volume deleted; `docker compose config -q` passes | Data is read with `psql` |

## The scaling mechanism, part by part

"Seen" counts come from the 132,851 SHADOW decisions: what Kavach would have done while the HPA owned the pods.
Code is under [ai/src/kavach_ai/domain](../../ai/src/kavach_ai/domain); tests under [ai/tests](../../ai/tests).

| Part | Code | Tested by | Seen on the cluster |
|---|---|---|---|
| P50, P95, P99 of all pods' requests together (nearest rank, never an average of pods) | `statistics/percentiles.py` | `test_percentiles_equal_numpys_nearest_rank`, `test_pods_are_combined_not_averaged` | every window |
| Normal level of demand, not moved by bursts | `policies/baseline.py` | `test_a_burst_does_not_redefine_normal`, `test_suspicious_windows_never_become_normal` | recorded with each decision |
| Shape of demand (rise, burst, fall) | `policies/burst.py` | `test_shapes` | recorded with each decision |
| Unusual workloads (Isolation Forest against robust distance) | `unusual.py`, `train.train_detector` | `test_detector_finds_planned_unusual_windows` | trained after the campaign; scores windows since 02:04 UTC, 22 December ([training status](ML_TRAINING_STATUS.md)) |
| Headroom: fixed 0, 5 or 10%, or adaptive (conformal, 5–30%) | `policies/headroom.py` | `test_headroom_misses_about_as_often_as_intended` | stored with each decision |
| Capacity of one pod: 0.8 × median of repeats | `policies/capacity.py` | `test_capacity_is_the_last_rate_before_the_first_failure` | sign-in 6.15, payments 5.47 standard requests/s (20 Dec) |
| Pods needed = demand ÷ (capacity × (1 − headroom)) | `policies/decision.py` | `test_chosen_pods_always_have_room_and_one_fewer_would_not` | `need` of every decision |
| A forecast may only add pods | `policies/decision.py` | `test_a_low_forecast_cannot_argue_real_demand_away` | not yet: 132,724 decisions say `no_trusted_forecast`; the other 127 had measurements too old to act on |
| Reaction to measured demand without a model | `policies/decision.py` | `test_without_a_model_it_reacts` | every decision so far |
| Stability: steps up, cool-down, a quiet minute before removing, longer when oscillating | `policies/decision.py` | `test_a_noisy_load_does_not_make_the_pods_flap` | `cooldown` 514, `oscillating_so_waiting_longer` 243, `step_limited` 187 |
| Safety: slow and busy adds a pod; a full database or pods that cannot start stop growth; old data changes nothing | `policies/decision.py` | `test_pods_that_cannot_start_and_a_full_database_stop_growth`, `test_old_measurements_change_nothing` | `still_slow` 524, `database_is_the_limit` 105, `slow_and_processors_busy` 75, `pods_cannot_start` 4, `measurements_too_old` 127 |
| OFF, SHADOW, ACTIVE | `application/use_cases/control.py` | `test_off_only_measures`, `test_shadow_decides_but_changes_nothing`, `test_active_scales_up_then_down_and_records_the_pods` | SHADOW in the campaign; ACTIVE in the demo, run 397 |
| Forecast health: a model 20% worse than "same as now" is no longer used, then withdrawn | `policies/learning.py`, `control.py` | `test_a_bad_model_is_distrusted_and_then_withdrawn` | no model in use yet |
| Never fights the HPA | `control.py` | `test_never_fights_another_autoscaler` | each strategy deletes the HPA before Kavach takes over |
| Real pods, measured to ready | Kubernetes API, `kavach.scalings` | `test_active_scales_up_then_down_and_records_the_pods` | 501 pods started by the HPA, median 9–10 s to ready |

## Findings and corrections

Numbered in the order they were found. Findings 1–3, 11 and 12 concerned the validity of the data; the others the operation of the system. No defect in money handling was found.

| # | Finding | Effect | Correction |
|---|---|---|---|
| 1 | 20 windows of preparation traffic had no run and counted as customer demand | Would have vetoed every model of the campaign (`validate_lacks_organic`) | Relabelled as pause run 386, nothing deleted; the experiment client now marks its whole session as a pause (protocol deviation 9) |
| 2 | "Every family in every part" was counted on windows | 50 s that teach nothing could reject a model trained on 16 hours | Counted on training examples (deviation 10) |
| 3 | Idle windows outside every run counted as ordinary demand | Two hours of silence started a training; models 56 and 57 were tested on silence (every simple rule had error 0.000) | Ordinary operation counts only where something arrived (deviation 12) |
| 4 | The dashboard never said why training was not happening | During the 29-hour campaign it looked broken | `GET /v1/services/{service}/training-status` and a status line on the models page, with the trainer's own rule |
| 5 | The retraining guide said an operator's request "works at any time" | False: it waits while anything is measured | Corrected |
| 6 | Run manifests did not name the machine or the container size | Results could not be tied to their hardware | Processor, cores, memory, kernel, image and resources are now in every manifest |
| 7 | The service page did not show completed requests, starting pods, throttling or database wait | Throughput could not be told apart from demand | Added, each chart with a one-line explanation and a table view |
| 8 | ACTIVE mode had never run on the cluster | Real scaling by Kavach was unverified | `demo` check added (deviation 11) and run once: Kavach started real pods (see the verdict) |
| 9 | pgAdmin ran only for looking at data | One more service to keep safe | Removed |
| 10 | A new customer's wallet page did not load after the campaign: the history query read all 514,246 ledger entries for a wallet with none | Customers with few payments could not see their wallet when the system was busy | The wallet is found first, so only its entries are read: 1.66 s → 9.7 ms. Cost weights unaffected (deviation 13, [API audit](API_AUDIT.md) A4) |
| 11 | After a controller restart, a pod whose first read failed had its whole past counted as one window: 108,451 arrivals, 20,151 requests/s, and a SHADOW decision for 5 pods | In ACTIVE mode this would have added 4 pods for nothing; the dashboard showed the spike for a day. Not training data (pause, incomplete) | A pod running before the controller started is only located on first contact (deviation 14, `test_the_past_of_a_pod_that_ran_before_reading_began_is_not_demand`). Charts now leave out incomplete windows, and pauses are no longer shaded as planned workload |
| 12 | The laptop slept twice during the campaign (7 h 15 min and 2 h 31 min, Windows system log): first "Button or Lid" 5 s after mains power was lost, then "Battery". In between it ran the campaign on battery | The two runs in progress stopped. Six valid runs (323, 325–328 and 12 s of 346) were measured on battery, where turbo is possible | Sleeps caught: both runs were marked invalid by the lateness check and repeated. The battery runs stay as recorded, named in the [provenance audit](DATA_PROVENANCE_AUDIT.md#interruptions-during-the-campaign); from tuning on, a run on battery, across a sleep or during a Windows update is invalid (protocol deviation 15). Lid on mains now does nothing. It happened again during tuning: mains lost at 13:50:23 UTC on 22 December, "Button or Lid" 35 s later, asleep until 01:30:48. Run 418 was voided by the runner, and run 407 by deviation 15 (an update 44 s after it) ([provenance](DATA_PROVENANCE_AUDIT.md#the-tuning-campaign)) |
| 13 | Building and loading images while the browser tests ran saturated the laptop: both backend pods missed their liveness checks for 30 s and were restarted (02:38 and 02:43 UTC, 22 December) | Two browser tests failed. During a measurement this would change the result | Not a code defect: the pods used under one core in total. The tests passed on a quiet machine. Rule kept: nothing else runs during a measurement ([interface audit](UI_UX_AUDIT.md#browser-runs)) |
| 14 | Every recorded pod change was linked to the controller's latest decision, even a SHADOW one that changed nothing | The dashboard could show a SHADOW recommendation as "settled" when the HPA happened to scale after it. Evidence query 10 was not affected: it counts a change as Kavach's only if the decision was applied | Only a change Kavach made itself now names its decision (`test_shadow_decides_but_changes_nothing`), and the dashboard shows an outcome only for applied decisions. Old records kept. Deployed at 03:33 UTC; on the live records the HPA's 2→1 change at 03:15 no longer appears as the outcome of SHADOW decision 134916, and the demo's 11 applied decisions keep theirs |
| 15 | Stopping a campaign (`campaign.py stop`) closed the run and its pauses at once, keeping the run's name (found 23 December, run 419) | The stopped run counted as one of its three attempts. Its last requests (41, in 2 windows ending 2.7 s after the stop) were stored outside every run, where they count as customers: too few to make a training example, so no model would have changed | The runner renames a stopped run as a restart does and closes runs and pauses only after the last window. Run 419 and its 2 windows were corrected by hand; no other window was affected. Two tests; they fail without the change |

## What this audit could not establish

- **Generality.** All measurements come from one laptop (Ryzen 5 5500U, turbo off) and one container size (0.5 core).
  They calibrate this environment. They are not evidence for production hardware ([limitations](../limitations.md)).
- **Real customers.** The demand shapes are designed. The models learn realistic, controlled demand, not people.
- **The comparison.** Tuning, the comparison of strategies and the component study have not run. No claim about
  Kavach being better than the HPA can be made yet. The offline study suggests what a forecast could add (fewer
  plans short of pods for the same number), but only a live comparison can show it
  ([training status](ML_TRAINING_STATUS.md#offline-study-of-the-collection)).
