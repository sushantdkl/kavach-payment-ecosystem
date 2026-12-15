# Specification

**Title:** AI-Powered Predictive Autoscaling for Resilient Digital Payment APIs Under Flash-Crowd and
Attack-Like Traffic. **Author:** Sushant Dhakal (240005). **Version:** 1.0, 15 December 2026.

The research questions and hypotheses are in [research-gap.md](research/research-gap.md).

## 1. Scope

A closed, sandbox digital wallet and merchant payment platform, and Kavach AI, a separate system that
forecasts demand and scales the platform's services.

**Out of scope:** real money, live providers, real identity documents, production or compliance claims,
DDoS protection, node or multi-region scaling, deep learning, reinforcement learning, language models.

## 2. Platform requirements

| ID | Requirement | Phase |
|---|---|---|
| A1 | Register, log in, refresh, validate, log out; passwords hashed with Argon2id | 1 |
| A2 | Refresh-token reuse revokes the session | 1 |
| A3 | Health, readiness and metrics on a separate port | 1 |
| W1 | Wallet opened per verified account; balance equals its ledger entries | 4 |
| W2 | Sandbox top-up from a system account | 4 |
| P1 | Transfer between customers | 4 |
| P2 | Merchant payment by checkout link and QR | 4 |
| P3 | State machine enforced in code and by database constraint | 4 |
| P4 | Idempotency key required on every request that moves money | 4 |
| P5 | Full and partial refunds, never above the paid amount | 4 |
| M1 | Merchant registration, approval, API keys, webhooks, reports | 4 |
| D1 | Admin roles, audit log, ledger verification, reconciliation | 4 |

## 3. Invariants, each with an automated test

1. Every ledger transaction balances.
2. The sum of all balances is zero across the system.
3. No customer wallet is negative.
4. One idempotency key produces at most one movement, also under concurrent requests.
5. A COMPLETED payment has exactly one posting; refunds never exceed it.
6. Ledger and audit rows cannot be updated or deleted by application roles.

## 4. Kavach requirements

| ID | Requirement |
|---|---|
| K1 | Collect per-service application, container and Kubernetes measurements every 5 s ([why](adr/0012-read-pods-directly.md)) |
| K2 | Measure safe capacity per pod, per service, before any model is used |
| K3 | Forecast at 5, 10, 15, 20, 30 and 60 s; compare three simple rules, Random Forest and XGBoost |
| K4 | Fixed and adaptive headroom |
| K5 | Burst rules and anomaly score, reported separately from demand |
| K6 | OFF, SHADOW and ACTIVE modes, plus manual override |
| K7 | Bounds, rate limits, scale-down wait, stale-metric rejection, reactive fallback |
| K8 | One owner of each deployment's scale; refuse ACTIVE while an HPA targets it |
| K9 | Gated retraining, versioning and rollback |
| K10 | Every decision logged with inputs, model version and reasons |
| K11 | Kavach's own CPU and memory measured and reported |

## 5. Service-level objectives

Chosen from Phase 2–3 calibration and **frozen before** any strategy comparison. Form: 95th-percentile
latency below X ms and error rate below 1% in each 5-second window, per service. X is blank on purpose.

## 6. Success criteria

The project succeeds if the comparison is valid, complete and reproducible, whatever it shows. Kavach
losing to a static allocation would be a finding, not a failure.
