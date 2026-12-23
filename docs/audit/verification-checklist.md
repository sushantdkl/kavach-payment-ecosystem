# Verification checklist

**227 of 280 done**, 16 partly, 37 open. An item counts as done only if the named test, file or measurement shows it.
Paths without a folder are inside `docs/`, `backend/` or `ai/`.


## 1. Research and thesis foundation (10/12)

| Item | State | Evidence |
|---|---|---|
| Original thesis proposal reviewed | Done | Read; changes listed in docs/thesis |
| Lecturer's latest feedback incorporated | Partly | The feedback given in the brief; nothing in writing was seen |
| Existing autoscaling systems researched (HPA, VPA, KEDA) | Done | research/current-autoscaling-systems.md |
| Predictive autoscaling literature reviewed | Done | research/literature-review.md |
| Digital payment architecture researched | Done | research/payment-system-architecture.md |
| ML algorithms researched and justified | Done | research/machine-learning-methodology.md |
| Adaptive resource headroom researched | Done | research/adaptive-resource-headroom.md |
| Anomaly detection and concept drift researched | Done | research/anomaly-detection.md |
| Research gap clearly identified | Done | research/research-gap.md |
| Literature comparison matrix completed | Done | research/literature-matrix.md, depth of reading noted |
| References verified | Done | research/references.md, checked against their records |
| Ethics and revised methodology approved | **Open** | **Only the supervisor and ethics office can do this** |

## 2. Clean Architecture and repository (14/15)

| Item | State | Evidence |
|---|---|---|
| Original Kavach prototype preserved | Done | Never written to; only read |
| New repository correctly configured | Partly | Local repository works; no GitHub address was given |
| Frontend, backend and AI separated | Done | frontend, backend, ai |
| Independent dependencies and configurations | Done | Own lock file and .env.example each |
| Independent Dockerfiles | Done | Three Dockerfiles, all built |
| Backend domain layer implemented | Done | backend domain/ |
| Backend application layer implemented | Done | backend application/ |
| Backend infrastructure layer implemented | Done | backend infrastructure/ |
| Backend presentation layer implemented | Done | backend presentation/ |
| AI engine follows Clean Architecture | Done | ai/tests/test_architecture.py |
| Dependency inversion implemented | Done | application/ports.py; wiring only in bootstrap/ |
| No circular dependencies | Done | test_architecture.py reads every import |
| No business logic inside API routes | Done | Routes only check the form and call a use case |
| No unnecessary abstractions or duplicate code | Done | ruff; one package per part, ADR 0014 |
| Architecture documented | Done | architecture/overview.md, 14 ADRs |

## 3. Frontend and website (20/20)

| Item | State | Evidence |
|---|---|---|
| Landing page | Done | Browser test |
| Registration and login | Done | Browser test |
| Customer dashboard | Done | Browser test |
| Wallet and balance interface | Done | Browser test |
| Fund transfer interface | Done | Browser test, and refusal of too much |
| Merchant payment interface | Done | Browser test |
| QR payment functionality | Done | Code read in the browser test and paid |
| Transaction history and receipts | Done | Browser test |
| Merchant dashboard | Done | Browser test |
| Merchant checkout and payment requests | Done | Browser test |
| Refund interface | Done | Browser test |
| Admin dashboard | Done | Browser test |
| Role-based navigation | Done | Each role sees its pages only |
| Protected routes | Done | Browser test: a customer is sent away |
| Responsive design | Done | Browser test at phone width; web only, as decided |
| Consistent minimalistic UI | Done | One small set of components; screenshots viewed |
| Loading, error and empty states | Done | Loading, error and empty states in every area |
| All buttons and forms functional | Done | 13 browser tests; every page opened without console errors |
| All pages connected to real APIs | Done | No page works without the API |
| No hardcoded or mock financial data | Done | None found |

## 4. Payment backend (20/20)

| Item | State | Evidence |
|---|---|---|
| Customer registration | Done | test_accounts.py |
| Secure authentication | Done | test_sessions.py |
| Role-based authorization | Done | test_staff.py |
| Account management | Done | Profile, password, sessions, freezing |
| Wallet creation | Done | Made with the account |
| Balance enquiries | Done | test_money.py |
| Internal fund transfers | Done | test_money.py |
| Merchant registration | Done | test_staff.py |
| Merchant payment processing | Done | test_money.py |
| Payment state machine | Done | domain/payments.py, also enforced by the database |
| Payment verification | Done | API of the shop and the public receipt |
| Transaction history | Done | test_history_pages_have_no_gaps_or_repeats |
| Double-entry ledger | Done | test_database_refuses_money_from_nowhere |
| Refunds and reversals | Done | test_refunds_together_never_exceed_the_payment |
| Payment idempotency | Done | test_the_same_key_pays_once_even_when_sent_together |
| Merchant webhooks | Done | test_webhook_is_signed_retried_and_delivered |
| Audit logs | Done | Cannot be changed by the application |
| Reconciliation | Done | test_reconciliation_agrees_and_then_finds_tampering |
| API documentation | Done | architecture/api.md and /docs of the API |
| Health and readiness endpoints | Done | On a port of their own, ADR 0006 |

## 5. PostgreSQL database (13/13)

| Item | State | Evidence |
|---|---|---|
| PostgreSQL configured | Done | 17 in Docker and in Kubernetes |
| Separate payment and AI databases | Done | kavach_pay_db, kavach_ai_db |
| Independent database credentials | Done | Two restricted roles |
| Database migrations working | Done | Run once, even when started together |
| Foreign keys and constraints | Done | database/README.md |
| Appropriate database indexing | Done | database/README.md |
| Connection pooling | Done | asyncpg pools |
| Atomic financial transactions | Done | One transaction for each movement |
| Concurrency handling | Done | Simultaneous transfers, refunds, payments |
| Exact monetary calculations | Done | Whole paisa |
| Duplicate payments prevented | Done | Key and unique rule |
| Ledger entries balanced | Done | Rule at commit, and reconciliation |
| Database backup and recovery documented | Done | npm run cluster:backup; steps in database/README.md |

## 6. Infrastructure and Kubernetes (12/16)

| Item | State | Evidence |
|---|---|---|
| Docker images build successfully | Done | Three images and experiments |
| Docker Compose works | Done | PostgreSQL only; pgAdmin removed on 22 December |
| Kubernetes cluster configured | Done | kind, cluster kavach-pay |
| Frontend deployment working | Done | http://localhost:8080 |
| Backend deployment working | Done | auth, payments, webhooks |
| AI API deployment working | Done | Answers the website |
| AI controller deployment working | Partly | Runs in SHADOW; ACTIVE is checked after training |
| Independent AI training process | Done | ai-trainer, low priority |
| Kubernetes Services configured | Done | kubectl get services |
| Resource requests and limits configured | Done | All pods |
| Health and readiness probes working | Done | /livez, /readyz |
| Actual pod creation verified | **Open** | Waits for the ACTIVE check |
| Actual pod removal verified | **Open** | Waits for the ACTIVE check |
| HPA configured and tested | **Open** | The calibration follows |
| Restricted Kubernetes permissions | Done | Two deployments, scale only |
| Environment variables and secrets configured | Done | Made locally, ignored by git |

## 7. Actual data collection — no synthetic data (17/18)

| Item | State | Evidence |
|---|---|---|
| Prometheus configured | Done | Scrapes all pods |
| Application metrics exposed | Done | On the operations port |
| Per-service CPU metrics collected | Done | From the pods |
| Memory metrics collected | Done | From Prometheus |
| Actual request rates collected | Done | Counted at arrival |
| P50, P95 and P99 latency collected | Done | Merged histograms |
| Actual error rates collected | Done | Failed and refused apart |
| Payment and authentication outcomes collected | Done | Status by endpoint |
| Database performance metrics collected | Done | Waiting time for connections |
| Replica and pod readiness metrics collected | Done | Every window |
| Historical observations stored | Done | kavach.windows |
| Dataset provenance recorded | Done | Each window names its run; each run its plan and seed |
| Missing and invalid observations handled | Done | Marked, not filled in |
| Controlled test traffic clearly identified | Done | Purpose of each run |
| No fabricated training observations | Done | None |
| No artificial CPU-burning workloads | Done | Real hashing and transactions only |
| No fabricated benchmark results | Done | None |
| Sufficient genuine data available for training | **Open** | Collection follows capacity |

## 8. Workload forecasting — Machine Learning (14/20)

| Item | State | Evidence |
|---|---|---|
| Normal workload baseline established | Done | domain/policies/baseline.py |
| Measured safe capacity per replica established | **Open** | Being measured |
| Moving average baseline implemented | Done | series.py |
| EWMA baseline implemented | Done | series.py |
| Naive last-value baseline implemented | Done | train.py |
| Lag features implemented | Done | features.py |
| Rolling statistical features implemented | Done | features.py |
| Random Forest implemented | Done | learners.py |
| XGBoost implemented | Done | learners.py |
| Models trained on actual system data | **Open** | Follows collection |
| Chronological dataset splitting | Done | test_split_is_chronological_and_keeps_runs_whole |
| Temporal data leakage prevented | Done | test_examples_never_cross_a_gap, test_features_cannot_see_the_future |
| Prediction horizon based on pod readiness time | Done | 11.5 s slowest start plus one 5 s measurement: 20 s, forecasting.md |
| MAE calculated | Done | accuracy.py, checked against known values |
| RMSE calculated | Done | accuracy.py |
| sMAPE calculated | Done | accuracy.py |
| Model comparisons completed | **Open** | Follows collection |
| Best model selected through validation | **Open** | Follows collection |
| Live workload predictions working | **Open** | Follows training |
| Actual versus predicted outcomes recorded | Partly | Built and tested; needs a model |

## 9. Anomaly and burst intelligence (10/13)

| Item | State | Evidence |
|---|---|---|
| Isolation Forest implemented | Done | learners.py |
| Normal workload observations identified | Done | From plans and the baseline |
| Temporary spike detection | Done | test_shapes |
| Sustained workload detection | Done | test_shapes |
| Recurring workload detection | Done | test_repeats_are_found_only_when_they_are_there |
| Abnormal workload assessment | Done | unusual.py |
| Workload recovery detection | Done | test_shapes |
| Application-level security signals included | Done | Refused and failed answers, mix of endpoints |
| Anomaly scores recorded | Partly | Stored with each window; needs a model |
| Legitimate flash crowds evaluated | **Open** | Follows collection |
| Attack-like workloads evaluated in isolated environment | **Open** | Follows collection |
| Anomalies not automatically treated as confirmed attacks | Done | Shown as *unusual*; blocks nobody |
| Resource protection safeguards implemented | Done | Smaller steps, maximum, budget |

## 10. Adaptive resource headroom (10/12)

| Item | State | Evidence |
|---|---|---|
| Actual safe processing capacity measured | **Open** | Being measured |
| Fixed 5% headroom implemented | Done | Setting of a service |
| Fixed 10% headroom implemented | Done | Setting of a service |
| Configurable headroom implemented | Done | 0 to 50% |
| Adaptive headroom implemented | Done | headroom.py |
| Forecast uncertainty considered | Done | Learns from misses of the forecast |
| Workload volatility considered | Done | The spread of recent errors |
| Pod readiness delays considered | Done | Horizon of 20 s follows 40 measured starts |
| Small spikes handled without unnecessary scaling | Done | test_a_noisy_load_does_not_make_the_pods_flap |
| Sustained demand triggers appropriate scaling | Done | test_policies.py |
| Database bottlenecks considered | Done | test_pods_that_cannot_start_and_a_full_database_stop_growth |
| Headroom policies experimentally compared | **Open** | Study and component runs follow |

## 11. Automatic learning and retraining (13/16)

| Item | State | Evidence |
|---|---|---|
| Continuous telemetry collection working | Done | Every five seconds |
| Automatic dataset validation | Done | Only complete, valid windows |
| Feature engineering pipeline automated | Done | dataset.py |
| Scheduled retraining implemented | Done | learning.py |
| Data-volume-triggered retraining implemented | Done | learning.py |
| Forecast degradation monitored | Done | test_a_bad_model_is_distrusted_and_then_withdrawn |
| Candidate model training working | Partly | In tests; with real data after collection |
| Candidate model evaluation working | Partly | In tests; with real data after collection |
| Model promotion criteria implemented | Done | test_promotion_needs_every_condition |
| Model registry implemented | Done | kavach.models with SHA-256 |
| Model versioning implemented | Done | Every version kept |
| Previous model rollback supported | Done | test_rollback_returns_to_the_earlier_model |
| Failed training handled correctly | Done | Old model stays; error recorded |
| Training isolated from payment processing | Done | Own pod, low priority, other database |
| Abnormal data cannot blindly redefine normal behaviour | Done | test_suspicious_windows_never_become_normal |
| Automatic retraining demonstrated with actual new observations | **Open** | Follows collection |

## 12. Kavach AI autoscaling controller (18/23)

| Item | State | Evidence |
|---|---|---|
| ML forecasts integrated with controller | Done | control.py |
| Capacity calculation implemented | Done | capacity.py |
| Replica recommendations implemented | Done | decision.py |
| Minimum and maximum replica limits | Done | Settings, also checked by the database |
| Scale-up policies implemented | Done | At most four at once |
| Scale-down policies implemented | Done | One at a time |
| Cooldown and stabilisation implemented | Done | One minute; three windows |
| Oscillation prevention implemented | Done | Waits twice as long when direction changes often |
| Pending pods considered | Done | test_pods_that_cannot_start_... |
| Stale metrics rejected | Done | test_old_measurements_change_nothing |
| Forecast-health checks implemented | Done | test_trust |
| Resource budgets enforced | Done | test_budget_is_shared |
| Cluster capacity checked | Partly | Pods that cannot be placed stop growth; free capacity is not asked beforehand |
| Reactive fallback working | Done | test_without_a_model_it_reacts |
| OFF mode working | Done | test_off_only_measures |
| SHADOW mode working | Done | test_shadow_decides_but_changes_nothing |
| ACTIVE mode working | Partly | In tests; in the cluster after training |
| No conflicting HPA and Kavach decisions | Done | test_never_fights_another_autoscaler |
| Manual emergency override working | Done | Ends by itself |
| Real Kubernetes scale-up verified | **Open** | Waits for the ACTIVE check |
| Real Kubernetes scale-down verified | **Open** | Waits for the ACTIVE check |
| Every decision recorded with explanation | Done | kavach.decisions |
| Actual scaling outcomes recorded | Partly | kavach.scalings in tests; in the cluster after training |

## 13. Kavach AI dashboard (18/22)

| Item | State | Evidence |
|---|---|---|
| Live system overview | Done | Page Kavach AI |
| Per-service CPU and memory charts | Done | Page of each service |
| Actual workload charts | Done | Page of each service |
| Workload prediction charts | Partly | Page exists; needs a model |
| Actual versus predicted comparison | Partly | Page exists; needs a model |
| Current and target headroom | Done | Settings and decisions |
| Available capacity | Done | "One pod can serve" |
| Model training status | Done | Page Models |
| Active model and version | Done | Page Models |
| Dataset size and readiness | Done | Windows measured, and examples of a model |
| Model evaluation metrics | Partly | Page exists; needs a model |
| Training history | Done | Page Models |
| Anomaly scores and history | Partly | Page exists; needs a model |
| Workload classification | Done | Overview |
| Current and desired replicas | Done | Overview and chart |
| Live pod status | Done | Ready, starting and wanted |
| Scaling event history | Done | Decisions and events |
| Scaling decision explanations | Done | Reasons in words |
| Experiment comparison interface | Done | Page Experiments |
| Measured results export | Done | Download CSV; scripts/campaign.py export |
| Honest insufficient-data and unavailable states | Done | Seen on every page before any data existed |
| No fake metrics or placeholder charts | Done | None |

## 14. Research experiments and evaluation (4/22)

| Item | State | Evidence |
|---|---|---|
| Static allocation baseline tested | **Open** | Protocol frozen |
| Tuned Kubernetes HPA tested | **Open** | Protocol frozen |
| Kavach AI tested | **Open** | Protocol frozen |
| Equivalent workloads used across strategies | Done | Same plan and seed, random order |
| Comparable resource configurations used | Done | Same limits, smallest and largest |
| Repeated experiments completed | **Open** | Follows |
| Normal workload evaluated | **Open** | Follows |
| Temporary spikes evaluated | **Open** | Follows |
| Sustained workloads evaluated | **Open** | Follows |
| Recurring workloads evaluated | **Open** | Follows |
| Attack-like workloads evaluated ethically | **Open** | Own isolated cluster only |
| Fixed versus adaptive headroom compared | **Open** | Follows |
| Retraining enabled versus disabled compared | **Open** | Offline study follows |
| P95 and P99 latency compared | **Open** | Follows |
| Error rates compared | **Open** | Follows |
| Throughput compared | **Open** | Follows |
| Scaling delays compared | **Open** | Follows |
| Resource consumption compared | **Open** | Follows |
| Scaling oscillation compared | **Open** | Follows |
| Raw experiment results preserved | Done | Every request on the cluster's disk, with hash |
| Negative findings documented | Partly | Invalid runs and wrong first measurements are in progress.md |
| Research limitations documented | Done | limitations.md |

## 15. Testing, security and reliability (18/19)

| Item | State | Evidence |
|---|---|---|
| Domain unit tests passing | Done | backend and ai |
| Application use-case tests passing | Done | backend and ai |
| API integration tests passing | Done | backend, real PostgreSQL |
| Authentication tests passing | Done | test_sessions.py, test_accounts.py |
| Financial integrity tests passing | Done | test_money.py |
| Concurrent payment tests passing | Done | test_money.py |
| Frontend end-to-end tests passing | Done | 13 browser tests |
| ML pipeline tests passing | Done | test_learning.py |
| Headroom calculation tests passing | Done | test_policies.py |
| Scaling controller tests passing | Done | test_control.py |
| Model retraining tests passing | Done | test_learning.py |
| Kubernetes integration tests passing | Partly | Reading answers of Kubernetes; scaling by the ACTIVE check |
| Payment platform works when AI is disabled | Done | No call from the platform to Kavach |
| Model failure fallback verified | Done | test_a_bad_model_is_distrusted_and_then_withdrawn |
| Monitoring failure handled safely | Done | test_blind_controller_changes_nothing |
| No exposed secrets | Done | History searched; none |
| Authorization verified across all roles | Done | test_each_role_can_do_only_its_work |
| Clean Architecture dependency checks passing | Done | Both packages |
| Linting and type checking passing | Done | ruff, TypeScript |

## 16. Documentation and GitHub (16/19)

| Item | State | Evidence |
|---|---|---|
| README with complete setup instructions | Done | README.md; not yet repeated on a second computer |
| Architecture diagrams | Done | architecture/overview.md |
| Database ER diagram | Done | database/README.md |
| API documentation | Done | architecture/api.md |
| Architecture Decision Records | Done | adr/ |
| ML methodology documented | Done | machine-learning/ |
| Feature engineering documented | Done | machine-learning/forecasting.md |
| Dataset collection methodology documented | Done | machine-learning/data.md |
| Automatic retraining documented | Done | machine-learning/retraining.md |
| Headroom mathematics documented | Done | algorithms/adaptive-headroom.md |
| Autoscaling decision logic documented | Done | algorithms/replica-calculation.md |
| Experiment methodology documented | Done | experiments/protocol.md |
| Research results documented | **Open** | Follows the experiments |
| Learning notes prepared for viva | Done | learning/viva-guide.md |
| Professional incremental commits | Done | git log |
| No unnecessary AI-tool branding | Done | None in code or commits |
| Required academic disclosures preserved | Done | ethics/ai-use-log.md |
| Correct repository pushed | **Open** | No GitHub address was given |
| Final implementation audit completed | **Open** | After the experiments |

## Product checks added on 16 December 2026

These checks supplement the original 280-item inventory. The earlier total refers to that inventory.

- [x] Separate password sign-in, trust enrolment, MPIN authorisation and recovery.
- [x] Refuse an edited review, a wrong MPIN and an unauthorised receipt.
- [x] Receive a transfer, scan personal and shop QRs, pay by link and return part of a payment.
- [x] Check transactions and the ledger, verify a new wallet observation on the AI page.
- [x] Check [responsive layouts and accessibility](../design/accessibility-audit.md).
- [x] Verify both database restores and run [model checks](functionality-verification.md) on a separate copy.
- [x] Deploy to the original cluster, repeat all 17 Edge tests and check Prometheus targets and Kubernetes events.
- [ ] Verify a physical mobile camera and assistive technology.
- [ ] Complete post-MPIN measurements and matched comparison runs before filling in the research results.
