# Review of the earlier prototype

Source: `Kavach-Ai`, commit `34dbaef`, inspected 15 December 2026. Nothing in it was changed.

## What it is

A finished study: one FastAPI service on a single-node kind cluster, eight seeded Locust workloads, a
collector, a Random Forest forecaster, an XGBoost pattern classifier, a controller with OFF, SHADOW and
ACTIVE modes, and a dashboard. It ran 126 final attempts, of which 120 were valid.

| Kavach compared with | p95 latency | SLO-violation time | Pod-seconds |
|---|---|---|---|
| Tuned HPA | 1,139 ms lower | 22.6 s lower | 222 more |
| Four static pods | 348 ms higher | 4.8 s higher | 82 fewer (not significant) |

## Correction to the brief

The brief says the prototype "primarily collects computer-level resource metrics". The code shows
otherwise: it collects per-pod CPU and memory, request rate, latency and replica state. The real reasons
for a new system are below.

| Limitation | Evidence | Answer here |
|---|---|---|
| CPU cost is a SHA-256 loop | `work()` in `payment-api/app/main.py` | Real password hashing and transactions |
| Injected 2 ms wait | `asyncio.sleep` in `work()` | Real database calls |
| No stored state | `"state_persisted": False` | PostgreSQL and a ledger |
| Deployed forecaster trained on simulated measurement | Thesis abstract; decision D024 | Measured data only |
| Refitted models had no skill | Training runs held no bursts | Every family in every partition |
| Demand measured as completed requests | `docs/LIMITATIONS.md` | Count arrivals |
| Readiness shared the business worker | D037 | Separate port and thread |
| Fixed capacity margin | `kavach/capacity.py` | Headroom is studied |

## What to carry forward as method, not code

Frozen protocols, randomised blocks, invalid runs kept with reasons, SHADOW before ACTIVE, one scale
owner, reason codes on every decision, and a quiet host during runs.
