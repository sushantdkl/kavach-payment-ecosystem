# Progress

| Part | State |
|---|---|
| Research, architecture, decisions | Done. Supervisor's review and the ethics answer are open |
| Payment platform, website, ledger | Done and tested |
| Kavach: measuring, forecasting, deciding, scaling, training | Built and tested; waits for recorded data |
| Docker, Kubernetes, Prometheus, Grafana | Running |
| Endpoint costs | Measured |
| Capacity, pod start, agreement with Prometheus | Being measured |
| Training data, offline studies | Next |
| Tuning, comparison, components | After that, by the frozen [protocol](experiments/protocol.md) |

## Journal

### 2026-12-15, research

- **The gap claim of the proposal is false.** Three Ant Group systems autoscale Alipay. The gap was rewritten around open,
  component-level evidence.
- BACC, a 2026 preprint, already sets margins by adaptive conformal inference. Adaptive headroom became a tested part, not
  an invention.
- 5% and 10% headroom choose different pods for only 18% of demand levels at six pods.
- Three payment-autoscaling items were left out because their peer review could not be confirmed.

### 2026-12-15, building

- The first backend mixed HTTP, rules and SQL. It was rebuilt in layers, and a test now keeps it so.
- **Counting requests misled the first decisions**, because a sign-in costs eight times a balance check. Demand became
  *standard requests* ([ADR 0011](adr/0011-weighted-demand.md)).
- Prometheus' scraping was too slow for decisions every five seconds. Kavach reads the pods itself
  ([ADR 0012](adr/0012-read-pods-directly.md)).
- The first cost of signing out was 0.05 ms, which is impossible. The cost of 907 sign-ins had been subtracted. Accounts
  and sessions are now prepared before the run.
- Compiling on the same computer during a run made the client late. The run was marked invalid and repeated.
- **Everything froze for seconds under load.** Memory, disk, database and single programs were ruled out one by one.
  Windows' counters then showed the processor falling from about 171% to 19% of its 2.1 GHz base speed. The collection
  was stopped. Its first runs were already marked invalid, because the client was late.
- **Turbo was switched off.** A limit of 99% changed nothing on this processor; the boost mode setting did. In a test of
  ten minutes with both services the speed stayed at 98.8% of 2.1 GHz and the client's P99 delay was 10 ms instead of
  over 2,000 ms. One pause of about two seconds remained. Costs, capacity, pod start and agreement are measured again,
  because the first values belong to another speed. Those are kept in `data/results/full-speed`.
