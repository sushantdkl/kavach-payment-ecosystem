# 0011 — Demand is counted in standard requests

**Status:** accepted, 2026-12-15.

**Context.** A sign-in hashes a password and costs about ten times as much processor time as checking a
session. With plain requests per second, the same number means very different work when the mix changes, so
one capacity per pod would be wrong.

**Decision.** Measure the processor time of each endpoint on an otherwise idle pod. Its weight is that cost
divided by the average cost of the usual mix. Demand is `sum(arrivals × weight) / seconds`. Capacity, forecasts
and decisions all use this unit.

**Alternatives.** A model per endpoint would need far more data. Processor use itself cannot serve as demand:
it stops growing when the pod is full, which is exactly when more pods are needed.

**Consequence.** Weights describe this code on this computer. They must be measured again after a change that
makes an endpoint cheaper or more expensive. Until then the rule for slow answers with busy processors
protects the service.
