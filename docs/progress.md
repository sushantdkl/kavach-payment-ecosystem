# Progress

| Part | State |
|---|---|
| Research, architecture, decisions | Done. Supervisor's review and the ethics answer are open |
| Payment platform, website, ledger | Done and tested |
| Kavach AI | Measurement, control and training tested. Initial forecast candidates rejected |
| Docker, Kubernetes, Prometheus | Running |
| Endpoint costs | Recorded before MPIN. Repeat required |
| Capacity, pod start, agreement with Prometheus | Recorded before MPIN. Repeat required |
| Training data | Two valid historical collection runs. Full collection pending |
| Offline studies | Next |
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

### 2026-12-15, measured at base speed

| | Sign-in service | Payment service |
|---|---|---|
| Highest safe rate of one pod, three repeats | 5.8, 7.7, 6.5 per second | 22.1, 22.1, 26.2 per second |
| Planned rate (80% of the median) | 5.2 | 17.7 |
| Pod start, median and slowest of 20 | 8.4 s, 11.5 s | 8.4 to 9.2 s, 10.3 s |
| P95, ours and Prometheus | 208.5 and 201.9 ms | 103.3 and 99.7 ms |
| P99, ours and Prometheus | 382.5 and 322.1 ms | 282.9 and 269.2 ms |

- One of 32 runs was invalid and repeated. The processor kept its speed in all readings.
- Prometheus differs most at P99 of the sign-in service, by 16%. It estimates inside buckets; we keep each duration.
- A pod now starts too slowly for a forecast of 15 s, so the horizon became 20 s.
- At low load the sign-in service already needs about 240 ms at P95, because of its password hash. Its objective of
  300 ms leaves little room. It was fixed earlier and stays.
- **The ledger check would have stopped working.** It took 7 s with 175,000 entries and requests end after 10 s. A browser
  test found it. This one request may now take two minutes. All entries agreed.
- All 13 browser tests pass against the cluster, and the new parts of the dashboard were looked at.

### 2026-12-16

- The website crashed for the owner. An old API from before the restructuring still held port 8000 and sent no
  permissions. It was stopped, and the website now names the problem when the versions differ.
- Passwords need 6 characters instead of 15, at the owner's request. The cost of that is in
  [ADR 0005](adr/0005-authentication.md).
- The laptop ran on battery from 22:05, at 88% of its base speed. The collection was paused until it had power again.

### 16 December 2026, product verification

- Updated the public site, security, wallet, shop, staff and AI portals. [Start here](design/user-flows.md).
- Verified the local build with 17 Edge tests and a separate accessibility sample. Two PostgreSQL backups were restored and checked. See [test evidence](audit/functionality-verification.md).
- Retested the model loader and training jobs on recorded data. Both candidates lost to the latest-value rule. Formal comparisons remain pending.
- Prepared a [separate thesis review copy](thesis/report/README.md) including the revised screens and remaining author tasks.
- Deployed all three images to the existing cluster and completed both migrations. The same 17 Edge tests passed on port 8080. All five Prometheus targets reported up. Both controllers remained in Shadow mode. The formal post-MPIN runs remain paused on battery power.
