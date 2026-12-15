# Literature matrix

**Depth read** is recorded honestly, because the thesis should not cite a claim nobody checked:

- **A**: abstract and bibliographic record.
- **P**: abstract plus selected passages of the full text (setup, results or conclusion).

Nothing here has had a complete close reading. Before citing a paper for anything beyond the row below,
read it in full. "Not checked" means the detail is not in the parts read.

## Closest work

### Liu et al. (2026), BACC — arXiv preprint, depth P
- **Problem:** autoscalers ignore how much of a fixed-period reliability budget is already spent.
- **Method:** any forecaster, plus Adaptive Conformal Inference, plus feedback control of risk.
- **Data:** Azure Functions traces in simulation; replay on single-node kind (Kubernetes 1.35). The service is a Go program doing configurable CPU work.
- **Algorithms:** ARIMA, and the pretrained Chronos family, as interchangeable forecasters.
- **Metrics:** SLO compliance and replica count, against HPA and OptScaler.
- **Findings:** met all 20 main simulated settings (HPA 16, OptScaler 12). Fixed over-provisioning complied but left 42–100% of the budget unused.
- **Limits:** synthetic service, no database, short cluster runs, not peer reviewed as of this review.
- **Relevance:** the strongest prior art for adaptive headroom.
- **Our difference:** a stateful transactional application, small tree models, and retraining tested as a separate factor.

### Zou et al. (2024), OptScaler — PVLDB, depth P
- **Problem:** separate proactive and reactive modules can conflict.
- **Method:** forecasts and an online CPU estimator feed one optimiser (model predictive control with chance constraints).
- **Data:** Alipay production workloads. **Algorithms:** deep forecaster, online linear regression.
- **Metrics:** SLO violations and CPU utilisation.
- **Findings:** over 36% fewer SLO violations than the compared autoscalers; deployed at Alipay.
- **Limits:** private platform and traces, so it cannot be repeated outside.
- **Relevance:** proves payment platforms *are* studied. **Our difference:** open, small, explainable.

### Wang et al. (2022, 2024), DeepScaling — SoCC and IEEE/ACM ToN, depth A
- **Problem:** low CPU targets waste resources. **Method:** forecast workload, estimate CPU, then choose a stable target.
- **Data:** Ant Group production. **Algorithms:** spatio-temporal graph network, deep network, deep Q-network.
- **Metrics:** SLO compliance, CPU stability, cores saved.
- **Findings:** the 2024 paper reports over 100,000 CPU cores saved per day across 1,900+ microservices.
- **Limits:** scale and data are out of reach here. **Relevance:** demand → utilisation → capacity is the same chain Kavach uses with simpler parts.

### Xue et al. (2022), meta reinforcement learning — KDD, depth P
- **Problem:** reinforcement learning adapts poorly to new workloads. **Method:** periodic forecaster plus a Neural Process guiding the policy.
- **Data:** Alipay applications. **Metrics:** forecast error, CPU stability. **Findings:** steadier CPU than Autopilot and FIRM; deployed online.
- **Limits:** opaque policy, data hungry. **Relevance:** justifies *excluding* reinforcement learning at this scale.

### Meng et al. (2026), BASE — IEEE TSC, depth P
- **Problem:** burst detectors mislabel predictable peaks. **Method:** prediction-based burst detection, deliberate over-estimation during bursts, reinforcement learning otherwise.
- **Data:** ten Wikimedia page-view traces replayed with k6 on an eight-VM Kubernetes 1.23 cluster with five benchmark applications.
- **Algorithms:** stacked ensemble. **Metrics:** SLO violations, resource cost.
- **Findings:** fewer violations at lower cost than the compared methods.
- **Limits:** page views are not payments. **Relevance:** a burst should mean "bigger than *forecast*", not merely "big".

### Abdullah et al. (2022), burst-aware autoscaling — IEEE TSC, depth A
- **Problem:** autoscalers ignore bursts. **Method:** forecasting, resource prediction and burst detection in one loop.
- **Data:** synthetic and realistic traces in simulation. **Algorithms:** not checked.
- **Metrics:** requests served, SLO violations, cost.
- **Findings:** ×5.17 reduction in SLO violations with higher cost than the baseline.
- **Limits:** simulation only. **Our difference:** live cluster, and cost always reported beside reliability.

## Uncertainty and spare capacity

### Shen et al. (2011), CloudScale — SoCC, depth A
- **Problem:** predictions are sometimes too low. **Method:** online demand prediction plus error handling.
- **Data:** RUBiS, Hadoop and IBM System S on Xen. **Metrics:** SLO conformance, cost, energy.
- **Findings:** higher SLO conformance at low cost, under 2% CPU overhead. **Limits:** virtual machines, vertical scaling.
- **Relevance:** the origin of correcting forecasts with a margin.

### Gandhi et al. (2012), AutoScale — ACM TOCS, depth A
- **Problem:** idle servers waste power. **Method:** keep just enough spare capacity and release it slowly.
- **Data:** 38-server multi-tier testbed. **Metrics:** response-time SLA, servers used.
- **Findings:** robust to changes in request rate, request size and server speed. **Limits:** long server start-up; no forecasting focus.
- **Relevance:** slow scale-down is itself a form of headroom.

### Pan et al. (2023), MagicScaler — PVLDB, depth P
- **Problem:** balance cost against violation risk under uncertain demand. **Method:** Gaussian-process forecaster, then a scaler constrained by uncertainty.
- **Data:** public series plus private Alibaba Cloud data. **Metrics:** forecast error, QoS violation, cost.
- **Findings:** outperformed the commonly used scalers it was compared with. **Limits:** heavy model, virtual-machine scale.

### Qian et al. (2022), RobustScaler — ICDE, depth A
- **Problem:** one instance per query (functions, registries). **Method:** non-homogeneous Poisson model with constrained optimisation.
- **Data:** real traces. **Metrics:** QoS and cost. **Limits:** a different serving model from long-running APIs.

### Zhang et al. (2025), AAPA — arXiv, depth P
- **Problem:** one policy for every workload shape. **Method:** classify into spike, periodic, ramp or stationary, then adjust by confidence.
- **Data:** 300,000 weakly labelled Azure Functions windows; simulator. **Metrics:** SLO violations, latency, a combined index.
- **Findings:** up to 50% fewer violations but 2–8× the resources under spikes.
- **Limits:** simulated; labels are rules, so classifier accuracy partly measures rule-copying.
- **Relevance:** a warning to report cost next to every reliability gain.

### Wang et al. (2026), SLO-Scaler — arXiv, depth P
- **Problem:** point forecasts hide uncertainty. **Method:** Bayesian LSTM plus dependency graph.
- **Data:** DeathStarBench Social Network, Alibaba 2022 trace. **Metrics:** violation rate, replicas, scaling events.
- **Findings:** 29–56% lower violation rate with 18–33% fewer replicas under bursts. **Limits:** repetition count not stated in the parts read; preprint.

### Gibbs and Candès (2021), Adaptive Conformal Inference — NeurIPS, depth P
- **Problem:** prediction intervals break when data shifts. **Method:** adjust one parameter online so long-run coverage holds.
- **Data:** two real datasets. **Findings:** coverage holds over long intervals without distribution assumptions.
- **Limits:** long-run guarantee only; short bursts can still be missed. **Relevance:** the candidate for adaptive headroom.

## Hybrid control and platform behaviour

### Bauer et al. (2019), Chameleon — IEEE TPDS, depth A
- **Problem:** trusting one proactive method is risky. **Method:** forecasts plus service-demand estimates plus reactive fallback.
- **Data:** five real-world-derived workloads in three clouds, about 400 hours. **Metrics:** user and elasticity metrics.
- **Findings:** best overall among five competitors. **Relevance:** Kavach's fallback follows it.

### Toka et al. (2021) — IEEE TNSM, depth A
- **Problem:** static HPA settings, changing load. **Method:** forecasters compete in a short loop; one parameter trades cost for risk.
- **Data:** collected web traces, simulation and measurement. **Findings:** far fewer lost requests for slightly more resources.
- **Relevance:** support for champion–challenger selection.

### Nguyen et al. (2020) — Sensors, depth P
- **Problem:** HPA behaviour is under-documented. **Method:** controlled experiments on metric source, scraping period and readiness probes.
- **Findings:** resource metrics and Prometheus metrics lead to different scaling. **Limits:** older Kubernetes version.

### Rzadca et al. (2020), Autopilot — EuroSys, depth A
- **Problem:** people over-request resources. **Method:** learning on job history plus tuned heuristics, horizontal and vertical.
- **Data:** Google's fleet. **Findings:** slack 23% against 46% for manual jobs. **Relevance:** recommendations were shown to users before being enforced, like shadow mode.

### Straesser et al. (2022) — ICPE, depth A
- **Problem:** research autoscalers rarely reach production. **Method:** experiments on a multi-service business application.
- **Findings:** six unsolved challenges; overloaded services confuse autoscalers. **Relevance:** test overload explicitly.

### Ben David and Bremler-Barr (2021), YoYo — CLOSER, depth P
- **Problem:** periodic bursts weaponise autoscaling. **Method:** attack experiments on Google Kubernetes Engine; XGBoost detector on response time, pods, nodes and CPU.
- **Findings:** Kubernetes remains vulnerable; the detector was accurate on their data. **Limits:** node scaling dominates cost, and we have no node scaling.

### Pintye et al. (2024) — Journal of Grid Computing, depth A
- **Problem:** which metrics should drive scaling. **Method:** statistical metric selection per application.
- **Findings:** up to 80% fewer QoS violations. **Relevance:** choose features by evidence per service.

## Learning over time and anomalies

### Lyu et al. (2024) — ACM TOSEM, depth P
- **Problem:** when to update operations models. **Method:** five update strategies compared.
- **Data:** Google and Alibaba traces, Backblaze disks. **Metrics:** performance, cost, stability.
- **Findings:** active updating beats a stationary model; drift-guided methods can beat simple periodic retraining; some ensembles are slow at prediction time.
- **Limits:** failure prediction, not demand forecasting.

### Poenaru-Olaru et al. (2023) — CAIN, depth A
- **Proposal** for a pipeline that picks a retraining method by drift type. Two pages; **no evaluation to cite**.

### Liu et al. (2008, 2012), Isolation Forest — ICDM and ACM TKDD, depth A
- **Problem:** profiling normal data is slow. **Method:** random partitioning; anomalies isolate in fewer splits.
- **Metrics:** AUC and time. **Findings:** favourable against ORCA, LOF and one-class SVM, with linear complexity.
- **Limits:** ignores time order; the threshold is ours to justify.

### Schmidl et al. (2022) — PVLDB, depth A
- **Method:** 71 detectors on 976 series. **Relevance:** choose a detector by evaluation, not reputation.

## Application architecture and method

### Laigner et al. (2021) — PVLDB, depth P
- **Method:** literature review, open-source analysis and a survey of 120+ practitioners.
- **Findings:** protecting constraints across services is a leading difficulty. **Relevance:** one database for money.

### Blinowski et al. (2022) — IEEE Access, depth A
- **Method:** one web application built four ways (monolith or microservices, Java or .NET), three environments.
- **Findings:** on a single machine the monolith performed better. **Limits:** one application.

### Papadopoulos et al. (2021) — IEEE TSE, depth P
- **Method:** eight principles plus a literature audit. **Findings:** few published studies follow them.
- **Relevance:** the checklist for our protocol.

### Wang et al. (2026), ScaleBench — workshop paper, depth P
- **Problem:** research autoscalers are hard to deploy and compare. **Method:** run them as native Kubernetes components.
- **Data:** Online Boutique on two-node K3s. **Findings:** the autoscaler's own resource use is not negligible.
- **Relevance:** measure and report Kavach's own CPU and memory.
