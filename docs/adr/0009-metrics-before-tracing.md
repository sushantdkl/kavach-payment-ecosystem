# 0009 — Prometheus first; tracing and Grafana when needed

**Status:** accepted, 2026-12-15

**Decision.** Prometheus client metrics and JSON logs from Phase 1. OpenTelemetry tracing is added in Phase
4 only if a latency question cannot be answered with existing histograms. Grafana is optional.

**Why.** Scaling uses metrics. With two services there are few cross-service paths to trace, and memory on
this machine is scarce.

**Consequence.** Request IDs are put in logs now, so tracing can be added without changing call sites.
