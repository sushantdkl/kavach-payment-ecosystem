# Verification record, 16 December 2026

## Environment

Windows, Edge through Playwright, Next production build and PostgreSQL 17. Two backups made at 09:33:42 Nepal time restored successfully. The payment dump was 40,520,728 bytes and the operations dump was 1,589,220 bytes. The restored payment database accepted migration 0005. Local tests used dedicated databases, with independent auth and payment processes for the final run. The verification instances used localhost only.

## Regression checks

| Scope | Result | Evidence |
|---|---|---|
| Payment API | 176 passed | PostgreSQL integration and domain tests, including account-bound PIN hashing, password proof, parallel attempts, lockout, one-time recovery, session expiry, amount checks and idempotency |
| Kavach AI | 120 passed | Existing percentile, statistics, learning, decisions, control and API tests. Missing Kubernetes credentials return an unavailable response. |
| Experiments | 32 passed | Workload and analysis regression suite |
| Website | 23 passed | Vitest. TypeScript check and production build succeeded. |
| Edge | 17 passed in 2 minutes | Customer, portal and QR suites on the final local build with live checks enabled. An earlier upload test failed when it set the input before the page was ready. The visible upload button now waits for hydration and the test uses the file chooser. |
| Layout and accessibility | 140 route-width checks and 22 axe samples | [Coverage and limitations](../design/accessibility-audit.md) |

For the cluster use the following from PowerShell after [setup](../design/user-flows.md). The browser tests write real sandbox accounts and payments. Keep browser traces off and protect the local screenshots.

```powershell
$env:WEBSITE = "http://localhost:8080"
$env:BROWSER = "msedge"
$env:CHECK_LIVE = "1"
npm run test:browser --prefix frontend
```

## What the browser demonstrated

- Registration, password visibility, confirmation of a new MPIN, login, invalid password, trusted quick sign-in, one-time recovery, logout and access boundaries.
- A recipient and balance check, refusal of a changed amount after review, a wrong MPIN, a successful transfer, insufficient funds, a stored receipt and both account histories.
- The generated QR for a 12.50 rupee request resolved through a PNG and through a browser canvas video stream. The stream stopped, denial exposed alternatives and an external payment code was rejected. The receiving page updated its balance after commit. A physical camera remains untested.
- A shop created a 349.50 rupee request, received a payment and returned 100 rupees. Repeat checkout was unavailable. A reusable shop QR also resolved and received 25.50 rupees. The staff reconciliation completed and a customer could not access the shop payment.
- During one local observation the overview advanced from 09:50:42 to 09:50:47 NPT while a second browser signed in and opened the wallet. The new sample contained `POST /v1/auth/login`, `GET /v1/auth/validate` and `GET /v1/wallet`. The service logs also recorded endpoint patterns for transfers, checkout and refunds. The browser regression repeats the wallet check.
- The locally observed service timings came from actual requests. No replica changes or Prometheus measurements were simulated. These local windows are excluded from the research comparison.

## Live cluster follow-up

All 17 Edge tests passed again against the deployed Kubernetes website in 3.3 minutes with `CHECK_LIVE=1`. This includes the file chooser, camera stream, reusable shop QR, full portal sweep, reconciliation and wallet observation test. The latter observed the update in 6.1 seconds including navigation and assertions. The temporary local preview servers and their PostgreSQL instances were stopped. The normal website remains on port 8080.

After the local checks, the approved forced WSL shutdown and restart of the stuck WSL service allowed Docker Desktop to recover. The original three Kavach containers were brought back up. No cluster was recreated. Both migration jobs completed, including `0005_pins_and_receiving.sql`. All eight deployments and both StatefulSets reported ready. The earlier cleanup pod failed during the outage and its replacement completed the job.

The customer, merchant and administrator entries all signed in on [the deployed website](http://localhost:8080). The merchant reached Himal Books. The administrator reached the ledger, operations overview, model list and event table. The Kubernetes event table contained 100 records, including warnings during restart. Both HPAs reported CPU readings after recovery. All five Prometheus targets were up, including the two backend pods and the controller. Both services were in Shadow mode, with Kubernetes HPA owning the replica counts. The overview showed a five-second interval, resource data, baseline, headroom, last decision and reactive fallback. The stored payment XGBoost model remained rejected.

From 10:13:30 inclusive to 10:15:10 exclusive NPT, the cluster recorded 112 sign-in service arrivals and 100 payment service arrivals, with zero 5xx responses, lost observations or unread pods in those windows. This was a functional check under browser traffic. Raw pod buffers sampled separately contained 87 auth and 78 payment completions. The custom P95 and P99 matched an independent sorted nearest-rank calculation for both buffers. Each sample had fewer than 100 completions, so P99 equalled the slowest observation. Neither this check nor the historical capacity shown on the dashboard establishes the new capacity.

## Independent pipeline check on the restored AI database

The snapshot contained 9,612 sign-in windows with 118,989 arrivals, 9,614 payment windows with 346,140 arrivals, two valid collection runs, seven invalid collection attempts and four invalid comparisons. No comparison was valid. The sole saved forecast was a rejected XGBoost candidate. After verifying its stored digest, the loader and prediction path returned finite predictions on 290 payment examples from the current temporal test split.

A separate restored copy ran the trainer’s operator-request path at a four-window horizon (20 seconds). Results below are test MAE in standard requests per second, rounded to six decimals. These are diagnostic reruns on incomplete historical data. They do not answer H1 or supply post-MPIN measurements.

| Service | Train / validate / test examples | Last value | Random Forest | XGBoost | Validation choice |
|---|---|---:|---:|---:|---|
| Sign-in | 1988 / 281 / 321 | 0.003471 | 0.008098 | 0.008843 | XGBoost |
| Payments | 1939 / 282 / 290 | 0.001057 | 0.024047 | 0.028830 | Random Forest |

Both candidates failed the promotion rule. Both validation and test splits lacked the recurring and day workloads. The anomaly jobs had 257 and 251 normal training windows respectively, with zero and two normal validation windows. They stopped for insufficient data. The existing promotion rules and statistical methods were retained. No candidate from this local check was put into the cluster.

## Research still open

Repeat endpoint costs, capacity, pod startup and agreement against Prometheus after deploying MPIN. Use mains power and an otherwise idle machine for the [frozen protocol](../experiments/protocol.md). Collect complete workloads, train, run offline studies, tune HPA, compare static allocation, HPA and Kavach, evaluate components and export all attempts. Historic records and failed attempts stay intact.
