# Training status

Written on 22 December 2026 from the database `kavach_ai_db`, the trainer's log and the code. Every figure can be
read again with [evidence/provenance.sql](evidence/provenance.sql) (queries 7 and 8) or on the models page.

## Why nothing trained during the campaign

The trainer is a separate pod. Every 60 seconds it asks one question first: is anything being measured? If yes, it
does nothing ([trainer.py](../../ai/src/kavach_ai/bootstrap/trainer.py)). Training uses the processor of the laptop
that runs the measured pods, so training during a run would change the measurement.

The collection campaign marked its whole duration as a pause (run 270, `collect-pause-20261220T193702`, opened
20 December 19:37 UTC). So the trainer waited from then until the campaign ended, by design. Its log shows the last
training before that, number 65, at 01:46 UTC on 20 December, and silence afterwards. During that training the pod
was killed once (exit code 137, cause no longer recorded by Kubernetes); it restarted, repeated the open training and
finished it. It stayed alive for the rest of the campaign.

Collection takes long because every run is real time: 12 blocks of 9 kinds of demand, 10 minutes each, plus a quiet
period before each run and repeats of invalid runs. That is about 19 hours of runs; with repeats and pauses the
campaign took about 30 hours. Nothing else may run on the laptop meanwhile.

This waiting was invisible: no page said why training was not happening. It now is visible. The models page shows
what the trainer will do next, with the measurement that holds it and the number of new windows
(`GET /v1/services/{service}/training-status`).

## Models before the campaign: 57 trained, none used

| Service | Random Forest | XGBoost | Promoted |
|---|---|---|---|
| backend-auth | 27 rejected | 1 rejected | none |
| backend-payments | 28 rejected | 1 rejected | none |

65 trainings ran from 15 to 20 December: 57 produced a model (kept, not promoted) and 8 stopped because there was
too little data. The unusual-workload detector was never trained: there were 275 to 282 normal windows to learn from
and none to choose a threshold with.

The last two models (56 and 57, 19 and 20 December) show why that period cannot count. Most of their 27,500 windows
were idle time: nothing arrived. On their test data every simple rule had an error of 0.000, and both learners a
sMAPE of about 200%, because the demand to forecast was zero. Those windows were later relabelled as pauses, and since this
audit idle windows outside a run never count ([protocol deviation 12](../experiments/protocol.md#deviations)).

## What is trained and how it is judged

| | |
|---|---|
| Forecast | weighted demand of one service, 20 s ahead, as a change relative to the recent mean |
| Features | 20, all from demand: level, 8 past values, 9 summaries of the last 3 minutes, refused share, endpoint concentration. No processor, memory or latency value ([features.py](../../ai/src/kavach_ai/domain/features.py)) |
| Methods | last value, 1-minute moving average, EWMA (0.5); Random Forest (200 trees, 4 settings); XGBoost (4 settings); seed 2026 |
| Split | whole runs in time order: oldest 70% train, next 15% choose the settings, newest 15% test. Examples are built inside one part, and cut at gaps |
| Errors | MAE, RMSE, sMAPE, shortfall while demand rises, and MAE per kind of demand |
| Promotion | on the test part: MAE at least 3% below the best simple rule and below the model in use, no larger shortfall while rising, no kind of demand more than 5% worse, every kind present in every part. Fixed on 15 December, before any result |
| Detector | Isolation Forest against a robust distance (median and MAD). Threshold: one false alarm per hour of normal windows. Used only if it finds at least half of the planned unusual windows when choosing |

Training accuracy is never used to choose: the settings are chosen on the second part, and judged on the third.

## Training on the collection of 20 to 22 December

The campaign ended at 01:46:40 UTC on 22 December. Training was held 16 more minutes, while the corrected trainer was
deployed (pause run 393). Then the trainer started by itself, because far more than 1,440 new windows were waiting.
No one asked for these trainings.

| Training | Service | Reason | Ran (UTC) | Forecast | Detector |
|---|---|---|---|---|---|
| 66 | backend-auth | enough new data: 12,591 windows | 02:02:54 to 02:04:43 | model 58, rejected | model 59, in use |
| 67 | backend-payments | enough new data: 12,596 windows | 02:04:43 to 02:06:33 | model 60, rejected | model 61, in use |

### Data

Only windows of the 104 valid collection runs taught, split by whole runs in time order:

| Part | Runs | Windows, auth / payments | Examples, auth / payments |
|---|---|---|---|
| Train | 73 | 8,837 / 8,846 | 8,308 / 8,436 |
| Choose settings | 15 | 1,814 / 1,812 | 1,449 / 1,521 |
| Test | 16 | 1,940 / 1,938 | 1,823 / 1,795 |

The test part holds one run of each attack and two of each other kind of demand. An example needs a minute of
history and the demand 20 s later from the same run, so there are fewer examples than windows.

### Forecasts: better on average, not used

Errors on the test part, in standard requests per second, 20 s ahead. EWMA was the best simple rule on the choosing
part, so it is the rule a model has to beat.

| backend-auth, model 58 | MAE | RMSE | sMAPE, % | Too low while rising |
|---|---|---|---|---|
| Random Forest (chosen) | **3.012** | **4.734** | **36.1** | 4.854 |
| XGBoost | 3.039 | 4.749 | 36.4 | 4.999 |
| EWMA | 3.606 | 5.658 | 40.7 | 5.540 |
| Moving average | 3.771 | 5.659 | 42.8 | **4.821** |
| Last value | 3.803 | 5.941 | 43.4 | 6.013 |

| backend-payments, model 60 | MAE | RMSE | sMAPE, % | Too low while rising |
|---|---|---|---|---|
| Random Forest (chosen) | **2.250** | **3.164** | **36.4** | **2.868** |
| XGBoost | 2.292 | 3.219 | 36.9 | 2.974 |
| EWMA | 2.502 | 3.594 | 39.5 | 3.628 |
| Moving average | 2.569 | 3.608 | 40.4 | 3.077 |
| Last value | 2.714 | 3.897 | 43.7 | 4.165 |

Random Forest's MAE is 16.5% (auth) and 10.1% (payments) below EWMA's, and it misses less of rising demand. It
still failed the rule fixed on 15 December, which allows no kind of demand to be more than 5% worse:

| Kind of demand | auth: Random Forest | auth: EWMA | Difference | payments: Random Forest | payments: EWMA | Difference |
|---|---|---|---|---|---|---|
| day | 2.206 | 2.050 | **+7.6%** | 2.054 | 1.919 | **+7.0%** |
| attack_credentials | 4.243 | 4.251 | −0.2% | 1.780 | 1.603 | **+11.0%** |
| ramp | 2.403 | 2.342 | +2.6% | 2.182 | 2.193 | −0.5% |
| steady | 1.643 | 1.734 | −5.2% | 1.299 | 1.346 | −3.4% |
| attack_probing | 1.500 | 1.505 | −0.3% | 1.671 | 1.817 | −8.0% |
| flash_crowd | 2.877 | 3.132 | −8.1% | 2.356 | 2.543 | −7.3% |
| spike | 3.447 | 4.041 | −14.7% | 2.968 | 3.106 | −4.5% |
| recurring | 4.234 | 6.176 | −31.4% | 2.609 | 3.107 | −16.0% |
| oscillating | 4.037 | 5.865 | −31.2% | 2.653 | 3.828 | −30.7% |

So the learners help most where demand changes quickly and repeats (oscillating, recurring, spikes), and help nothing
on slow changes. On "day", the slowest kind, even "the same as now" (2.038 for auth) beats Random Forest. Both models
were rejected, and Kavach keeps scaling on measured demand. The rule was not relaxed after seeing this.

How strong is this evidence? The failures rest on one or two runs of 10 minutes each (two "day" runs, one
credential attack). One more collection block could move them either way. The result is also from one laptop, one
cluster and synthetic demand: it says nothing about other hardware or real customers.

### Detectors: in use

| Model | Service | Method chosen | Threshold | Choosing part | Test part |
|---|---|---|---|---|---|
| 59 | backend-auth | Isolation Forest | 0.755 | recall 0.546, F1 0.699 | precision 0.889, recall 0.369, F1 0.522, 1.16 false alarms per hour |
| 61 | backend-payments | robust distance | 35.240 | recall 0.639, F1 0.772 | precision 0.950, recall 0.585, F1 0.724, 0.77 false alarms per hour |

Both found more than half of the planned unusual windows when choosing, so both were put to use. On the test part
the auth detector finds only 37% of them. A detector never adds or removes pods. While a window looks unusual and the
guard is on (the default), Kavach adds at most 2 pods at a time instead of 4, so an attack cannot make it rent many
pods at once ([decision.py](../../ai/src/kavach_ai/domain/policies/decision.py)). Unusual windows also do not move
the learned normal level, and outside runs they never teach.

## Offline study of the collection

Run on 22 December, 03:14 to 03:26 UTC, on the same 104 runs and the same time-ordered split
([study files](../../data/results/studies/), command `start study`). No load was sent. At 20 s it reproduces models
58 and 60 exactly.

**Every horizon.** Test MAE of Random Forest against EWMA, the simple rule chosen on the choosing part at every
horizon, and the kinds of demand on which Random Forest was more than 5% worse:

| Horizon | auth: RF / EWMA | Better | Kinds > 5% worse | payments: RF / EWMA | Better | Kinds > 5% worse |
|---|---|---|---|---|---|---|
| 5 s | 2.055 / 2.384 | 13.8% | day | 1.699 / 1.836 | 7.4% | day |
| 10 s | 2.491 / 2.893 | 13.9% | day | 1.902 / 2.107 | 9.7% | day |
| 15 s | 2.800 / 3.302 | 15.2% | day | 2.102 / 2.334 | 9.9% | day, attack_credentials |
| **20 s** | 3.012 / 3.606 | 16.5% | day | 2.250 / 2.502 | 10.1% | day, attack_credentials |
| 30 s | 3.191 / 3.956 | 19.3% | none | 2.323 / 2.656 | 12.5% | steady, attack_credentials |
| 60 s | 3.639 / 4.282 | 15.0% | steady, recurring | 2.507 / 2.923 | 14.2% | steady, attack_credentials |

XGBoost is within 2% of Random Forest up to 20 s and within 5% beyond. Random Forest also misses less of rising
demand than EWMA at every horizon.
Only the sign-in forecast at 30 s has no kind of demand more than 5% worse. The horizon stays 20 s: it was fixed
before the data from the time a pod needs to start, and choosing it now, after seeing this, would fit the rule to
the result.

**Headroom, replayed.** The sizing formula alone (no speed limits, pods counted as available in time) on the test
part. A plan is short when the demand 20 s later needs more pods than planned. A forecast may only add pods.

| Plan | auth: pods, short | payments: pods, short |
|---|---|---|
| Measured demand, 10% headroom | 2.15, 17.3% | 1.87, 16.4% |
| Measured demand, 20% headroom | 2.38, 14.1% | 2.05, 13.2% |
| Random Forest, 5% headroom | 2.25, 13.8% | 2.05, 9.9% |
| Random Forest, 10% headroom | 2.36, 11.9% | 2.17, 7.5% |
| Random Forest, adaptive headroom | 2.83, 6.9% | 2.52, 4.6% |
| Perfect forecast, no headroom | 2.28, 0% | 1.97, 0% |

With about the same number of pods, the forecast leaves the service short less often: 11.9% against 14.1% for
sign-in (2.36 and 2.38 pods), 9.9% against 13.2% for payments (2.05 pods each). This is potential, not a live result:
real pods take 7 to 11 s to start, and the forecast has not passed the rule.

**Retraining.** XGBoost trained once on the first two blocks, against XGBoost trained again on every earlier block,
each tested on the next block of nine runs. Training again was better in all 8 blocks after the first: mean MAE
2.946 against 2.837 (sign-in) and 2.377 against 2.266 (payments). Both beat "the same as now" (3.220 and 2.594).
This supports retraining as data arrives.

## Retraining from now on

The trainer starts a training for the first of these reasons, if at least 720 new windows (one hour) could teach:
no model yet, live forecasts 1.5 times worse than promised, 1,440 new windows, six hours since the last training, or
an operator's request. A window can teach only if it belongs to a valid collection run, or to ordinary operation in
which something arrived. Comparison, capacity and pause windows never teach. While anything is measured, it waits.

A champion is watched live: if its last 60 forecasts are more than 20% worse than "the same as now", it stops being
used, and Kavach scales on measured demand alone.
