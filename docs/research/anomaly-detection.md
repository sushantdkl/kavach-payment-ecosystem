# Anomaly and burst detection

## Three questions, kept apart

| Question | Component | Output |
|---|---|---|
| How much demand is coming? | Forecaster | Requests per second |
| What shape is the workload? | Burst rules | Steady, spike, ramp, sustained, recurring, oscillating, recovering |
| Does this look unlike normal operation? | Isolation Forest | Score from 0 to 1 |

None of them answers "is this an attack?". Nothing in the system may claim that.

## Why rules for shape

Shape can be defined directly. A spike is demand above the forecast upper bound that returns within 30
seconds; sustained demand stays above it. Transparent rules can be defended line by line. A classifier
trained on rule-made labels would mostly learn the rules back, a weakness visible in AAPA and in the
prototype's classifier, whose score fell from 0.85 on generated data to 0.49–0.59 on measured runs.

Following BASE, a burst is measured **against the forecast**, so an expected peak is not called a burst.

## Isolation Forest

The forest splits data at random. A point far from the rest is separated in a few splits, so a short
average path means a high anomaly score. It needs no labelled anomalies. It ignores time, so each input
row summarises a window.

**Inputs:** authentication failure ratio, invalid-request ratio, mix of endpoints compared with its
baseline, successful-transaction ratio, concentration of requests per account, rate of change and
variability. CPU is recorded but never sufficient by itself.

**Training data:** windows from validated normal operation. The contamination setting is not guessed; the
threshold is chosen on validation data for a stated false-alarm rate, at most one false flag per hour of
normal traffic.

**Baseline to beat:** a robust z-score, `|x − median| / (1.4826 × MAD)`, on the same features. If the
forest does not beat it, the simpler method is used.

## How it is evaluated

Labels come from the workload schedule, written *before* the run: for example, "03:00–04:00, credential
failures at 40%". Reported: precision, recall, false alarms per hour and detection delay. Flash crowds of
valid customers are included as negatives, because the costly mistake is treating a busy day as abuse.

## What a flag may change

| It may | It may not |
|---|---|
| Limit the size of each scale-up step | Stop scaling that demand requires |
| Withhold the window from training | Block or slow a user |
| Extend the scale-down wait | Exceed the replica ceiling |
| Raise an operator notice | Label traffic malicious |

The trade-off is real. If abusive traffic is processed normally, scaling for it costs money; if legitimate
traffic is mistaken for abuse, under-scaling fails customers. Kavach chooses availability within a fixed
maximum cost.
