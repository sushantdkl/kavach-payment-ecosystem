# Forecasting demand

**Code:** [features.py](../../ai/src/kavach_ai/domain/features.py), [train.py](../../ai/src/kavach_ai/application/use_cases/train.py), [learners.py](../../ai/src/kavach_ai/infrastructure/forecasting/learners.py)

## Target

`target = (demand in h windows − demand now) / mean of the last minute`

The horizon `h` covers one measurement, one decision and the measured start time of a pod. Forecasting further
would be harder and gain nothing.

Measured on 15 December 2026, 40 starts: median 8.4 to 9.2 s, slowest 11.5 s. With one measurement of 5 s that is
16.5 s, so `h` is 4 windows, 20 s.

Why the *change*, relative to the recent mean? A tree answers with averages of what it saw in training. It can never
predict 500 if it only saw 300. "Twice as much as now" can be learned at 50 and used at 500.

## Features (schema 1)

All are known at the moment of the forecast, and need three minutes of history.

| Feature | What it tells |
|---|---|
| `log_level` | how busy it is |
| `lag_0 … lag_11` | the last minute, divided by its mean |
| `mean_15s`, `mean_30s`, `mean_180s`, `ewma` | the same at several speeds |
| `max_60s`, `deviation_60s` | how restless demand is |
| `slope_30s`, `growth_30s`, `acceleration` | whether it rises, and whether the rise gets faster |
| `refused_share`, `top_endpoint_share` | what kind of requests come |

**Latency and processor time are left out on purpose.** They depend on the number of pods, so a model could learn
our old scaling decisions instead of the customers.

A change in this list raises the schema number. A model of another schema is refused, not fed with wrong columns.

## Methods

| Method | Idea |
|---|---|
| Last value | nothing will change |
| Moving average | as in the last minute |
| EWMA | the same, but recent windows count more |
| Random Forest | the average of 200 trees, each grown on another sample |
| XGBoost | trees in a row, each correcting the ones before |

Each tree method tries four settings. The best on the *choosing* part is tested once on the *test* part.

## Metrics

| Metric | Meaning | Caution |
|---|---|---|
| MAE | average error in requests per second | easy to understand, hides rare large errors |
| RMSE | the same, large errors count more | |
| sMAPE | error in percent | jumps around when demand is near zero |
| Shortfall while rising | how much too low it was when demand grew | the error that costs customers time |

For scaling the last one matters most, and MAE alone would hide it.
