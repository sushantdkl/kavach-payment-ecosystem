# Experiment protocol

**Frozen on 15 December 2026, before the first comparison run.** The numbers live in
[protocol.py](../../experiments/src/experiments/protocol.py). Any later change is listed under *Deviations*.

## Question

Does Kavach keep the latency objective more often than a tuned Kubernetes autoscaler, and what does that cost in
pods?

## Order of work

| Step | What | Output |
|---|---|---|
| 1 `costs` | processor time of every endpoint, alone on one pod | weights of standard requests |
| 2 `capacity` | rising constant rates on one pod, three times | safe rate per pod |
| 3 `start` | time until a new pod serves, quiet and under load | the horizon of the forecast |
| 4 `agreement` | our percentiles and those of Prometheus for the same requests | check of our measuring |
| 5 `collect` | nine kinds of demand in random order, both services at once, scaled by an HPA | training data |
| 6 `study` | methods, horizons, headroom and retraining on recorded data | offline results |
| 7 `tune` | HPA targets 200, 250, 300 and 350 millicores per pod | the HPA that Kavach must beat |
| 8 `compare` | static, tuned HPA, Kavach | **the main result** |
| 9 `components` | Kavach with headroom 0%, 5%, 10% and adaptive, without the anomaly safeguard | what each part adds |

## Strategies

| Code | Strategy | Forecast | Headroom | Anomaly safeguard |
|---|---|---|---|---|
| S0 | `static-N`: enough for 95% of the seconds of the tuning plans | – | 10% | – |
| S1 | `hpa-M`: the best tuned target, 60 s before it removes pods | – | by target | – |
| S2–S4 | `kavach-0`, `kavach-5`, `kavach-10` | yes | fixed | no |
| S5 | `kavach-adaptive` | yes | adaptive | no |
| S6 | `kavach-full` | yes | adaptive | yes |

The HPA gets the target with the fewest failed windows; within one percentage point, the cheapest. Its wait before
removing pods is the same minute that Kavach waits. The default of five minutes would cost it pods for no reason.

## Demand

`compare` uses spike, flash crowd, ramp, recurring bursts and a credential attack with wrong passwords. Every plan
is ten minutes long and follows from a family and a number. Five numbers (blocks) are used, none of which was used
for tuning or training. All strategies of a block meet the same plan, request by request, in random order.

Requests start at their planned moment, also when earlier ones are unanswered. Latency counts from that moment, so
waiting is never hidden.

## Outcomes

- **Main:** share of five-second windows that fail the objective. A window fails when its P95 is above the
  objective or more than 1% of its requests got no answer or a server error.
- **Price:** pod-seconds, including pods that are still starting.
- Also reported: P50, P95 and P99 of the run, share of slow requests, most pods, number of scalings.

The objectives are 300 ms for the sign-in service and 200 ms for the payment service. They were set after looking
at unloaded latency and before any capacity or comparison run.

## Rules

1. The models are fixed during a comparison. Training waits until it is over.
2. Every run starts from one ready pod (static: N) and three quiet minutes.
3. A run is invalid if our own client was late (P99 above 100 ms), could not send, or if more than 5% of the
   windows are missing. It is repeated at most twice. Every attempt is kept, with its reason.
4. A failed run of a strategy is never invalid for that reason. Bad latency is a result.
5. Nobody uses the computer for other heavy work.

The database is **not** reset between runs. It grows by the same amount for every strategy, and the random order
keeps that from favouring one.

## Analysis

The unit is a run, not a request. Differences are paired within blocks. Reported are the mean difference with a
bootstrap 95% interval, an exact Wilcoxon signed-rank test and its effect size
([analysis.py](../../experiments/src/experiments/analysis.py)).

With five pairs, the smallest possible p-value is 0.0625, so a single kind of demand **cannot** show significance.
The main test therefore pools all 25 pairs of a service. Two questions are tested per service, S6 against S1 and S6
against S0, with Holm's correction over all tests. Everything else is descriptive.

Fewer failed windows with more pods is not simply better. Both numbers are always shown together.

## Deviations

All of them were made before the first tuning or comparison run.

1. **15 December 2026: turbo off.** The processor slowed down sharply under load. Steps 1 to 4 were measured again at
   base speed, with lower rates in step 2. Objectives, plans, strategies and the analysis did not change.
2. **15 December 2026: invalid collection runs are repeated** twice at most, as rule 3 already said for comparisons.
3. **15 December 2026: the horizon is 20 s instead of 15 s**, by the rule of step 3. At base speed the slowest pod
   start was 11.5 s. `study` also judges 20 s. No model had been trained before this change.
