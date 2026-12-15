# Implementation roadmap

A phase starts only when the previous gate has evidence. Durations are not given, because the submission
date and weekly hours are yours to set against this order.

| Phase | Build | Gate: evidence required |
|---|---|---|
| 0 | Research, architecture, specification | Documents reviewed by you and your supervisor; ethics question answered |
| 1 | Authentication service | Tests pass against real PostgreSQL; security behaviours shown |
| 2 | Containers, kind, Prometheus, collector | Every required metric seen for every pod during a smoke run |
| 3 | Capacity, static and HPA baselines | Repeated capacity within a stated spread; HPA tuned on calibration runs only |
| 4 | Core service: ledger → wallet → transfers → merchants → payments → refunds → webhooks | All six invariants hold under concurrent tests |
| 5 | Data collection | Every workload family in every partition; manifests complete |
| 6 | Forecasting | Four models compared on unseen runs, per workload family |
| 7 | Headroom and anomalies | Replay first, then cluster; compared with simple baselines |
| 8 | Retraining | Promotion, rejection and rollback each demonstrated |
| 9 | Controller | SHADOW reviewed, then ACTIVE within limits |
| 10 | Final experiments | Planned matrix complete; invalid runs reported |
| 11 | Dashboard and presentation | Shows recorded data only |

## If time runs short

Cut in this order: request-rate HPA baseline → 15% and 20% headroom → merchant reports → admin
screens → retraining in ACTIVE mode (evaluate it offline instead). Never cut: ledger invariants, static
versus HPA versus predictive, repetitions, or limitations.

## Largest risks

| Risk | Early sign | Response |
|---|---|---|
| Laptop memory | Paging, missed scrapes | Two services at most under test; nothing else open |
| Database limits throughput before pods do | Adding pods changes nothing | Report it; compare `auth`, which is CPU-bound |
| Headroom levels indistinguishable | Same replica counts in replay | Smaller pods, higher ceiling, or drop levels |
| Too little varied data | A family missing from a partition | Schedule collection by family, not by day |
| Scope | Phase 4 grows | Follow the cut order |
