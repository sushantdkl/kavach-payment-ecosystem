# The algorithms of Kavach

Every calculation that decides something is our own code, without NumPy, Pandas or Prometheus quantiles.
Those are used only to check it. Each file explains one step in the order in which the system runs them.

| Step | File |
|---|---|
| 1. Measure every request | [latency-measurement.md](latency-measurement.md) |
| 2. P50, P95, P99 | [percentile-calculation.md](percentile-calculation.md) |
| 3. Means, spread, slope, forecast errors | [statistical-analysis.md](statistical-analysis.md) |
| 4. What is normal | [workload-baseline.md](workload-baseline.md) |
| 5. What shape demand has | [burst-detection.md](burst-detection.md) |
| 6. How much to keep free | [adaptive-headroom.md](adaptive-headroom.md) |
| 7. How many pods | [replica-calculation.md](replica-calculation.md) |

**Demand** is counted in *standard requests per second*. A sign-in costs far more processor time than a
balance check, so 10 sign-ins are more work than 10 balance checks. Each endpoint has a weight, its
measured cost divided by the average cost of the usual mix, and demand is `sum(arrivals × weight) / seconds`.
