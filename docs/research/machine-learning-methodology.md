# Machine-learning methodology

## The question the model answers

> Given what this service has done up to now, how many requests per second will arrive *H* seconds from now?

It predicts **demand**, never replicas. Converting demand to replicas is arithmetic that can be checked by
hand.

## Target

The target is *arriving* requests, not completed ones. When a service saturates, completions stop growing
while demand continues. A model trained on completions would learn that overload means demand has levelled
off. The prototype recorded completions, and its limitations document lists this problem.

## Horizon

A forecast is useful only if a pod can be ready when it comes true:

`H ≥ metric age + decision interval + pod start-up to readiness`

The prototype measured 3.8–4.0 s start-up with a cached image. A service with a database pool may take
longer, so it will be measured again. Horizons of 5, 10, 15, 30 and 60 s are all evaluated, and the
shortest one that covers the 95th-percentile delay is used.

## Features

All features use only data available at decision time: arrival-rate lags, rolling mean, median, standard
deviation and maximum, slope, share of each endpoint, requests in flight, CPU and throttling per ready
pod, recent latency and errors, and ready replicas. Time-of-day features are excluded unless the data
spans enough days to learn from them.

## Models

| Model | Role |
|---|---|
| Last value | The bar to beat; very strong at short horizons |
| EWMA | Cheap smoothing baseline |
| Random Forest | Averages many trees; robust and needs little tuning |
| XGBoost | Builds trees that correct earlier errors; often accurate, easier to overfit |

Trees cannot predict above the largest target seen in training. This matters for flash crowds, so models
are also trained on the *change* from the current value, and the controller always takes the larger of the
forecast and the observed load.

## Splitting without leakage

- The unit is a **run** or a continuous day, never a row. Neighbouring seconds are nearly identical, so
  random splitting would put copies of training data in the test set.
- Runs are ordered in time: oldest for training, then validation, then the newest for testing.
- A gap of at least the longest window plus the horizon separates the partitions.
- Final-comparison runs never train or tune any model.

The prototype's refitted models showed no skill because its earliest, training runs contained no bursts.
**Every partition must contain every workload family**, and this is checked before training.

## Metrics

MAE and RMSE in requests per second; sMAPE; MAPE only where actual demand exceeds a stated floor, with the
excluded share reported. Skill is `1 − MAE_model / MAE_last-value`. Results are split by workload family,
and **under-prediction during rises** is reported separately, because a good average can hide it.

## Automated retraining

```mermaid
flowchart LR
  A[New telemetry] --> B{Complete and valid?}
  B -- no --> X[Quarantine with reason]
  B -- yes --> C{Enough data or error drift?}
  C -- yes --> D[Train challenger]
  D --> E{Beats champion on newer unseen runs?}
  E -- no --> F[Keep champion, log result]
  E -- yes --> G[Shadow]
  G --> H[Promote, keep old version]
  H --> I{Error rising?}
  I -- yes --> J[Roll back or go reactive]
```

Initial acceptance rule, frozen before evaluation: validation MAE at least 3% lower than the champion, no
workload family more than 5% worse, and under-prediction during rises not worse. The comparison uses data
newer than *both* models' training data. Windows flagged as unusual are held back and labelled, not
silently learned or deleted.

Retraining runs as a separate, resource-limited job and never during a measured run, because the
prototype showed that background CPU work invalidated experiments on this laptop.

## Why not deep learning?

There will be hours of data, not months. Tree models train in seconds, can be inspected, and run inside
the control loop without a GPU. If they do not beat last-value, that is a result to report, not a reason
to reach for a larger model.
