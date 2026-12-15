# Literature review

Status: Phase 0, 15 December 2026. Citations resolve in [references.md](references.md). Per-paper
records, including how much of each paper was actually read, are in
[literature-matrix.md](literature-matrix.md).

**Search method.** Titles were found through web search and the reference lists of two surveys, then
confirmed against Crossref, OpenAlex, arXiv or the publisher. Peer-reviewed work and official
documentation came first. Three "payment autoscaling" items (two on ResearchGate, one on Zenodo) were
excluded because their peer review could not be confirmed and their headline numbers come from
simulation. This is a structured review, not a systematic one: there was one reviewer and no
pre-registered protocol.

## 1. Reactive autoscaling and where it fails

The Horizontal Pod Autoscaler (HPA) computes `ceil(current_replicas × current_metric / target_metric)`
and skips the change when the ratio is within a tolerance, 10% by default (Kubernetes, 2026a). Its
weakness is structural. It acts on load that has already arrived, and new pods need time to become ready.

Two less obvious weaknesses matter here.

- **Unready pods are set aside.** When scaling on CPU, HPA excludes pods that are not ready and then
  assumes they use 0% for a scale-up (Kubernetes, 2026a). A saturated pod that fails its readiness probe
  can therefore *suppress* scaling. The earlier Kavach prototype measured this stall directly, and it
  explained much of that prototype's advantage over HPA.
- **The metric pipeline matters.** Nguyen et al. (2020) show that the metric source and scraping period
  change HPA behaviour.

Straesser et al. (2022) ask why research autoscalers rarely reach production, and show that overloaded
services break common autoscalers. A fair HPA baseline must therefore be tuned, and its health checks
must not share a queue with business traffic.

## 2. Predictive autoscaling

Forecasting demand before scaling is long established: PRESS (Gong et al., 2010), Roy et al. (2011) and
CloudScale (Shen et al., 2011) all predate Kubernetes. Three results shape this project.

- **Keep a reactive fallback.** Chameleon (Bauer et al., 2019) combines several forecasters with a
  reactive mechanism, because relying on one proactive method is risky.
- **No single forecaster always wins.** Toka et al. (2021) let several methods compete in a short
  evaluation loop. That supports comparing models here rather than assuming XGBoost is best.
- **Forecast demand, then convert.** Most systems predict workload and map it to resources separately,
  which keeps the decision explainable.

Deep and reinforcement learning methods exist (Dang-Quang & Yoo, 2021; Xue et al., 2022; Wang et al.,
2022). They need far more data than one student testbed produces and are harder to explain. Grinsztajn
et al. (2022) found tree ensembles still competitive on tabular data, and lag features are tabular.

## 3. Payment platforms have been studied

The original proposal said none of the literature targets digital payment APIs. **That claim is wrong and
must not be repeated in the thesis.** Ant Group's systems run on the Alipay payment platform:

- Xue et al. (2022) deployed meta reinforcement learning at Alipay.
- DeepScaling (Wang et al., 2022, 2024) reports deployment over 1,900 microservices.
- OptScaler (Zou et al., 2024) combines proactive and reactive modules through model predictive control.

These are closed systems at very large scale, using deep models and private traces. An outside
researcher cannot reproduce them, and none exposes the payment logic underneath. That narrower
statement is defensible.

## 4. Bursts and attack-like traffic

Abdullah et al. (2022) detect bursts within a predictive loop and evaluate by trace-driven simulation.
BASE (Meng et al., 2026) separates predictable peaks from uncertain bursts. It argues that
statistical detectors mislabel predictable peaks. Ben David and Bremler-Barr (2021) show that periodic
bursts make Kubernetes oscillate between scaling up and down, raising cost while harming performance.

Jung et al. (2002) characterised how flash events differ from denial of service. Xie and Yu (2009) note
that application-layer attacks can mimic a flash crowd. Volume alone cannot separate the two. Kavach will
report *unusual behaviour*, never *an attack*.

## 5. Spare capacity and uncertainty

Adaptive headroom is not new. CloudScale corrects for prediction error, and AutoScale (Gandhi et al.,
2012) maintains "just the right amount of spare capacity". Queueing theory gives the reason: safe
utilisation rises with the number of servers (Halfin & Whitt, 1981), so a fixed percentage cannot be
right at every scale.

Recent work derives the margin from forecast uncertainty: MagicScaler (Pan et al., 2023), RobustScaler
(Qian et al., 2022), AAPA (Zhang et al., 2025) and SLO-Scaler (Wang et al., 2026). **BACC (Liu et al.,
2026) is the closest to our plan.** It wraps any forecaster with Adaptive Conformal Inference (Gibbs &
Candès, 2021) and reports that fixed over-provisioning met its objective but left 42–100% of the violation
budget unused. BACC's testbed is also a single-node kind cluster. Its workload is a Go service doing
configurable CPU work, with no database.

## 6. Drift and retraining

Gama et al. (2014) and Lu et al. (2018) define concept drift and the ways to adapt to it. Lyu et al.
(2024) compared five update strategies on Google, Alibaba and Backblaze data and found that active
updating beats a stationary model. Poenaru-Olaru et al. (2023) propose a drift-triggered maintenance
pipeline for AIOps models. Breck et al. (2017) list production tests, including comparing a model with a
simpler one before release. Cloud vendors already re-forecast automatically, so "automated retraining" is
not novel by itself. What is rarely measured is whether *gated* retraining changes scaling outcomes.

## 7. Anomaly detection

Isolation Forest (Liu et al., 2008, 2012) isolates unusual points with random splits. It is fast and does
not need anomalies in training. It scores points, not time order, so trend and variability must be
supplied as features. Schmidl et al. (2022) evaluated 71 time-series detectors on 976 datasets to help
practitioners choose, because the right detector depends on the task. Kavach compares Isolation Forest with a
simple robust z-score.

## 8. Payment architecture

Helland (2012, 2016) explains why retries are unavoidable and why operations must be idempotent. Stripe's
public documentation shows the same ideas in practice: idempotency keys, unordered and possibly repeated
webhooks, and an immutable double-entry ledger. Khalti tells merchants to confirm with a server-side
lookup rather than trusting the redirect. Laigner et al. (2021) found developers struggle to protect
constraints that span microservice databases. On one machine, Blinowski et al. (2022) measured a monolith
outperforming its microservice version. Together these support one database and few services.

## 9. Evaluation method

Papadopoulos et al. (2021) set out eight principles for cloud experiments, starting with repetition and
reported variability, and found few studies follow them. Schroeder et al. (2006) show that open and
closed load generators give different results; a closed generator slows down with the system and hides
overload. Bergmeir and Benítez (2012) discuss validating forecasters on ordered data. Hyndman and Koehler
(2006) explain why MAPE fails near zero.

## 10. What this means for Kavach

| Finding | Design consequence |
|---|---|
| Payment autoscaling exists at Alipay | Claim reproducibility and transparency, not "first" |
| Uncertainty-based margins exist (BACC) | Treat adaptive headroom as a method to *test*, and cite BACC |
| HPA sets unready pods aside | Give health checks their own path, and tune HPA |
| No forecaster always wins | Compare four, and include last-value |
| Constraints across databases are hard | One PostgreSQL database for all money movement |
| A monolith wins on one machine | Modular monolith, splitting only where scaling differs |
| Retraining is common but rarely evaluated | Test it as its own ablation, with a promotion gate |
