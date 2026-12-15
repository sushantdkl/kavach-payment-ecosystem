# 0012 — Kavach reads raw observations from the pods; Prometheus stays

**Status:** accepted, 2026-12-15. Replaces the two-second interval of requirement K1.

**Context.** Percentiles of several pods cannot be combined after they were calculated. A Prometheus histogram
gives an estimate, limited by the width of its buckets, and its rates lag behind by the scrape interval.

**Decision.** Each pod keeps its latest raw observations. Kavach finds the pods through the Kubernetes API, reads
them directly every **five** seconds and calculates percentiles from all observations together. Prometheus scrapes
the same services independently, and serves Grafana and the cross-check.

**Why five seconds and not two.** A P95 needs at least 20 requests. At the normal rates of this platform two
seconds often hold fewer. A new pod also needs several seconds to become ready, so deciding more often would
not add pods sooner.

**Consequence.** If Kavach is down, nothing is lost for the platform: dashboards and the reactive autoscaler of
Kubernetes work from Prometheus and metrics-server. If a pod cannot be read, the window is marked incomplete, and
no pod is ever removed on incomplete measurements.
