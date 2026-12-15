# Adaptive resource headroom

## Four ideas that are easily confused

| Term | Meaning | Example |
|---|---|---|
| Processing headroom | Gap between safe capacity and the load we plan for | Safe 50 RPS, plan for 45: 10% |
| CPU request | What the scheduler reserves for a pod | 250m |
| CPU limit | A hard ceiling; reaching it causes throttling | 500m |
| HPA tolerance | A dead band in which HPA does nothing | ±10% |

Tolerance is **not** headroom. It can let a service run 10% *over* target without reacting. Unused CPU on
the node is not headroom either, unless the scheduler and limits let the pod use it.

## Definitions

- `C`: safe capacity of one pod, the highest rate at which the service objective holds with margin.
- `h`: headroom fraction. Operating target per pod is `C(1 − h)`.
- `D`: planned demand, the larger of observed and trusted forecast demand.

`replicas = ceil( D / (C × (1 − h)) )`

## Small clusters hide small headrooms

Replicas are whole numbers, so 5% and 10% often give the same answer. With `C = 50`:

| Demand | 5% (47.5 per pod) | 10% (45 per pod) |
|---:|---:|---:|
| 100 | 3 | 3 |
| 130 | 3 | 3 |
| 138 | 3 | 4 |
| 180 | 4 | 4 |
| 188 | 4 | 5 |

The two policies differ only when demand lies between 45n and 47.5n. Up to 6 pods those ranges cover
52.5 of 285 RPS, or **18%** of demand levels. Up to 12 pods it is 34%.

This shapes the experiment. With one to six pods, as in the prototype, a 5%-versus-10% comparison could
show "no difference" purely through rounding. We therefore use small pods and a higher replica ceiling
where memory allows, report how often the policies *actually chose different replica counts*, and test
headroom by replaying recorded demand before spending cluster time.

## Adaptive rule (candidate)

1. Keep recent forecast errors `e = actual − forecast` at the chosen horizon.
2. Take the error level that demand rarely exceeds: the `1 − α` quantile, `q`.
3. Plan for `forecast + max(q, 0)`. The implied headroom is `h = q / (forecast + q)`.
4. After each outcome, nudge `α`: after an under-prediction become more cautious, otherwise relax slightly.
   This is Adaptive Conformal Inference (Gibbs & Candès, 2021).
5. Clamp `h` to 5–30%, and to what the cluster can schedule.

Volatility needs no separate term, because volatile demand produces larger errors. Start-up time enters
through the horizon. Latency and errors stay in the emergency rule, so one signal is not counted twice.

**Worked example.** Forecast 200 RPS and `q` = 30. Plan for 230, implied headroom 13%, replicas =
`ceil(230/50)` = 5. In calm traffic with `q` = 5, plan for 205 (raised to 210.5 by the 5% minimum), and
the answer is also 5: the rounding effect again.

## Hypothesis and fair test

The brief proposes that 5–10% spare capacity helps. It is a hypothesis. Compared are 5, 10, 15, 20% and
adaptive, with the same model, capacity and safety rules.

A policy that uses more pods will usually have lower latency, which is not evidence of being *smarter*.
Adaptive headroom is better only if it has fewer violations at equal pod-seconds, or fewer pod-seconds at
equal violations. The results chapter will plot both axes together.

## Limits

Conformal coverage is a long-run property. It does not promise that the next burst is covered, and it lags
at the start of a surge. Prior art (BACC) is acknowledged in the [research gap](research-gap.md).
