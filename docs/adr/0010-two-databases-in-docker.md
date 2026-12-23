# 0010 — Two PostgreSQL databases in Docker, and no required pgAdmin

**Status:** accepted, 2026-12-15. Replaces the role names and schemas of [0003](0003-one-postgresql-database.md);
its main point, one transaction for all payment data, still holds.

**Context.** Kavach must never reach customer data, and the platform must work when Kavach is off. The
laptop's own PostgreSQL also serves other projects.

**Decision.**

- One PostgreSQL 17 server, two databases: `kavach_pay_db` and `kavach_ai_db`. Each has its own restricted
  role, and neither role may open the other database.
- It runs in Docker: as a StatefulSet with its own volume in the cluster, and from `docker-compose.yml`
  (port 5433) for development.
- pgAdmin is optional: `docker compose --profile tools up -d`. No program connects to it or waits for it.
  *Amended 22 December 2026:* pgAdmin was removed. Looking at the data is done with `psql` in the container, and
  staff see payments, the ledger, the audit log and reconciliations in the website.

**Alternatives.** A second server would isolate load as well, at about 100 MB more memory on a laptop that
has little. Processor time of PostgreSQL is therefore shared, and recorded.

**Consequence.** Any client can look at the data, for example `psql` inside the container:
`docker compose exec postgres psql -U kavach_owner kavach_pay_db`.
