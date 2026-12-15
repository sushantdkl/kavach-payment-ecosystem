# 0003 — One PostgreSQL database with a schema per module

**Status:** accepted, 2026-12-15. Roles and schemas were refined in [0010](0010-two-databases-in-docker.md).

**Context.** Debit, credit, payment state, idempotency record and outbox event must all commit or all fail.

**Decision.** One database. Schemas `auth`, `core`, `ledger`, `outbox`, each with its own role and least
privileges. The ledger role can insert and read but not update or delete.

**Alternatives.** A database per service with sagas (Garcia-Molina & Salem, 1987): correct, but it exposes
intermediate states and needs compensation logic, with no research benefit here.

**Consequence.** PostgreSQL is a shared limit. This is realistic, and it is measured rather than hidden.
