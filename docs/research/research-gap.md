# Research gap

## What we must not claim

| Tempting claim | Why it fails |
|---|---|
| "No one has studied autoscaling for payments" | Alipay deployments: Xue et al. (2022), Wang et al. (2022), Zou et al. (2024) |
| "Adaptive headroom is new" | Shen et al. (2011), Gandhi et al. (2012), Pan et al. (2023), Liu et al. (2026) |
| "First to combine forecasting with a reactive fallback" | Netflix Technology Blog (2013), Bauer et al. (2019) |
| "Automated retraining is new" | Cloud vendors refresh forecasts; Lyu et al. (2024) compare strategies |
| "Detects DDoS attacks" | Not designed or evaluated for that |

The original proposal makes the first claim. The thesis must correct it, and saying so in the viva shows
that the review did its job.

## What remains open

In the work reviewed, studies sit in one of two groups.

1. **Real payment platforms, closed evidence.** Large deployments with private traces and deep models.
   Others cannot repeat the result or inspect the application.
2. **Open evidence, simplified applications.** Reproducible studies that use trace simulation, synthetic
   CPU work or general benchmarks. They do not include a transactional service in which money must balance
   and the database can become the bottleneck.

Between them, these questions were not answered together in anything reviewed:

- Does predictive scaling still help when part of the delay comes from a database that more pods cannot
  speed up?
- How much benefit comes from the *forecast*, how much from the *headroom*, and how much from simply
  running more pods?
- Does gated retraining change scaling *outcomes*, or only forecast error?

## Gap statement

> Existing payment-platform autoscalers are evaluated on closed production systems, while reproducible
> studies mostly use simulated or synthetic services. There is little open, component-by-component evidence
> on whether lightweight forecasting, adaptive headroom, anomaly-aware safeguards and gated retraining
> improve reliability and resource efficiency for a working, database-backed payment application.

This is an **empirical and integrative** contribution. No new algorithm is claimed. "Little" is limited to
the literature searched here, and the search will be repeated before submission.

## Research questions

- **RQ1 (forecasting).** How accurately can lightweight models forecast short-term demand for individual
  payment services from measured telemetry, compared with last-value and EWMA?
- **RQ2 (scaling).** Compared with static allocation and tuned HPA, how does predictive scaling affect tail
  latency, errors, SLO violations, stability and resource use?
- **RQ3 (components).** What does each addition contribute: fixed headroom, adaptive headroom, then
  retraining with anomaly safeguards?
- **RQ4 (responsibility).** How can such experiments be run and reported so that limits are visible and
  nothing is usable against real services?

RQ1, RQ2 and RQ4 continue the proposal's questions. RQ3 extends its burst-awareness question.

## Hypotheses

- **H1.** At the operating horizon, at least one tree model has lower MAE than last-value on unseen runs.
- **H2.** During demand rises, predictive scaling has less SLO-violation time than tuned HPA.
- **H3.** At similar pod-seconds, adaptive headroom has no more SLO-violation time than the best fixed level.
- **H4.** After a change in workload, gated retraining lowers forecast error against a frozen model.

Each can fail, and a failure will be reported. The prototype is a reason for caution: there, four static
pods beat both autoscalers on latency.

## Contributions, if the work succeeds

1. An open, reproducible payment testbed whose telemetry comes from real transactions in a closed system.
2. A component-by-component comparison that reports reliability and cost together.
3. Evidence about when the database, not the pod count, limits performance.
4. A published record of negative results and invalid runs.
