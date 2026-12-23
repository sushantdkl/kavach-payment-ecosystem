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
4. **20 December 2026: lower rates in step 1.** Payments now check a PIN, which is hashed like a password. Sign-ins,
   transfers and payments are measured at 3 requests per second, payment requests at 15. The earlier 8 sign-ins per
   second were above what one pod can serve at base speed, so their cost from 15 December is not exact. `costs` now
   stops if a pod uses more than 80% of its processor limit.
5. **20 December 2026: the objective of the payment service is 300 ms instead of 200 ms.** Decided after step 1 and before
   step 2. The 200 ms came from the latency before the PIN. Alone at 3 requests per second, a transfer now takes 129 ms at
   the median and 388 ms at P95, a sign-in 138 ms and 383 ms. Both services hash a secret in about a third of their
   requests, so both get the same objective. An objective that one unloaded pod cannot keep would fail every strategy.
   Steps 1 to 4 are repeated with PINs; the values of 15 December describe the system without them.
   *Checked afterwards:* that run shared the computer with a browser. On a quiet computer one pod kept 200 ms up to about
   4 mixed requests per second and 300 ms up to about 7. So 200 ms was possible, but with roughly twice the pods.
6. **21 December 2026: collection starts again from the first block.** The runs of 15 December, two of them valid, were
   made before the PIN. They are kept as `...-before-pin` and are not used. Training waits until `collect` has ended,
   and the minutes between its runs are not training data.
7. **21 December 2026: capacity is the median of all finished repeats**, 12 and 9 instead of three. The job had restarted
   after bad repeats, and keeping only the last set would have favoured good ones. See the journal.
8. **21 December 2026: the processes of Kubernetes that run the HPA no longer need a lease**, so a short pause cannot
   switch the HPA off for half a minute.
9. **22 December 2026: preparation traffic is never training data.** An audit found 50 seconds before the first
   collection run (210 sandbox sign-ins, 173 top-ups) stored without a run, so they counted as ordinary demand. They
   were relabelled as a pause (run 386); nothing was deleted. The experiment client now marks its whole session as a
   pause, so its preparation, renewals and the gaps between runs cannot be stored as customers. See
   [the provenance audit](../audit/DATA_PROVENANCE_AUDIT.md).
10. **22 December 2026: "every kind of demand in every part" is judged on training examples, not windows.** A stretch
    too short to give one example (the 50 seconds above) would otherwise have vetoed every model of the campaign
    while teaching and judging nothing. The promotion rule itself did not change. No model had been trained on the
    collection of 20 to 22 December before this change.
11. **22 December 2026: a functional check of ACTIVE mode, `demo`, was added.** It gives Kavach one service for one
    flash-crowd plan with its own seed (700001), so that real scaling by Kavach can be verified before `compare`. It
    is not a comparison: it has no stage, its windows are never training data, and no setting of Kavach may be
    changed because of what it shows. Every run manifest now also names the machine and the container resources.
12. **22 December 2026: idle windows outside every run are not training data.** After a campaign, the controller keeps
    storing five-second windows in which nothing arrives. They held no run, so they counted as ordinary demand: two
    hours of silence would have started a training, and its newest part would have been silence the older parts
    never had, so every model would have been rejected. Ordinary operation now counts only where something arrived,
    for training and for the count that starts one. Collection runs are unchanged. The campaign of 20 to 22 December
    had no such windows: its 20 runless windows were relabelled under deviation 9.
    The first training on that campaign waited for this code: a pause (run 393) held the trainer from the end of
    the campaign, 01:46:40 UTC, until the corrected trainer was running, 02:02:17 UTC.
13. **22 December 2026: the payment history reads only the customer's own entries.** After the campaign it read the
    whole ledger backwards for a wallet with few or no entries, and a new customer's wallet page did not load. This
    changes the system under test after collection, so its effect was checked first: the scripted payers that read
    their history have about 2,000 entries each, and for them the old query already stopped after about 6,800
    entries (27 ms). The weights of 20 December are kept; costs and capacity were not measured again.
14. **22 December 2026: a pod that was running before the controller started is not counted from its start.** The
    controller's first round only notes where every pod's counters stand. If that first read of a pod failed, the
    next round counted everything the pod had served since it started as one window's demand. This happened once,
    when the controller was replaced at 01:58 UTC on 22 December: one payments window recorded 108,451 arrivals
    (20,151 standard requests per second) and a SHADOW decision for 5 pods. That window lies in pause run 393 and is
    marked incomplete, so it never taught; it is kept as recorded. Now the first successful read of such a pod only
    notes its position, and the window is marked incomplete. A pod started later is still counted from zero.
    Collection runs were unaffected: the largest window of a valid run holds 504 arrivals (auth) and 311 (payments).
15. **22 December 2026, written before the tuning campaign started: a run is also invalid if, at any time during it,
    the laptop ran on battery or slept, or if Windows downloaded or installed an update during it or in the two
    minutes after it.** On battery the processor limits differ (highest state 100% instead of 99%, so turbo is
    possible; lowest 5% instead of 80%), so such a run measures another computer. The client's lateness check
    catches a sleep but not a change of power source. At 08:19 UTC on 22 December, with no traffic, a backend pod was
    unready for 25 s and the HPA started pods; 86 s later Windows logged the first download of a burst of updates,
    hence the two minutes. After each campaign the Windows System log is read (Kernel-Power 105 and 42, WindowsUpdateClient
    19, 43 and 44). An affected run is marked invalid with the reason, and starting the same command again repeats
    it, within rule 3's two repeats. The collection of 20 to 22 December is not changed by this rule. Its valid
    runs 323 and 325–328 ran on battery, and run 346 for 12 s; they stay as recorded and are named in the provenance
    audit, because a collection run is training data for demand, which the client sets, and is not a comparison.
