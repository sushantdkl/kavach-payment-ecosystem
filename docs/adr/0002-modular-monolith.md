# 0002 — Modular monolith, with authentication separate

**Status:** accepted, 2026-12-15. Revisit after Phase 5 measurements.

**Context.** The concept drawing shows nine backend boxes. Laigner et al. (2021) report that protecting
constraints across services is a leading difficulty, and Blinowski et al. (2022) measured a monolith
performing better on a single machine.

**Decision.** Three application deployments: `auth`, `core` and `worker`. The nine boxes are modules.

**Why authentication is separate.** Password hashing is deliberately CPU-heavy. Mixed with light wallet
reads, its cost would hide their behaviour and one "requests per pod" figure would mean nothing.

**Alternatives.** Nine services: more memory and network hops, and distributed transactions for money. One
service: nothing to study about scaling different workloads.

**Consequence.** We can compare a CPU-bound and a database-bound service. We cannot claim results about
deep microservice call chains.
