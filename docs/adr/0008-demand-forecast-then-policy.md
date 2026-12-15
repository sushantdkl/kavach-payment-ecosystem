# 0008 — Models predict demand; a deterministic policy chooses replicas

**Status:** accepted, 2026-12-15

**Decision.** Forecasters output requests per second. Isolation Forest outputs a score. A pure function with
no hidden state turns these, measured capacity and limits into a replica count plus reason codes. The same
function runs in tests, replay, SHADOW and ACTIVE.

**Alternatives.** Predict replicas directly (learns the old autoscaler's habits) or reinforcement learning
(needs far more experience and is hard to explain).

**Consequence.** Every decision can be recomputed by hand from its log line.
