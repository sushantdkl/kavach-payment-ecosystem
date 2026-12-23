# The two databases

One PostgreSQL server runs in Docker and holds two databases. Each program signs in with a role that can open
only its own database. Why: [ADR 0010](../adr/0010-two-databases-in-docker.md).

| Database | Role of the program | Schemas | Holds |
|---|---|---|---|
| `kavach_pay_db` | `kavach_pay_app` | `auth`, `pay` | people, sessions, money |
| `kavach_ai_db` | `kavach_ai_app` | `kavach` | measurements, models, decisions |

The owner role `kavach_owner` creates tables. No running service uses it.

## Payment database

```mermaid
erDiagram
    accounts ||--o{ sessions : "signs in"
    sessions ||--o{ refresh_tokens : "renewed by"
    accounts ||--o| merchants : owns
    accounts ||--o| ledger_accounts : "wallet"
    merchants ||--o| ledger_accounts : "shop money"
    transactions ||--|{ entries : "two or more"
    ledger_accounts ||--o{ entries : changes
    merchants ||--o{ payments : asks
    accounts |o--o{ payments : pays
    payments ||--o{ refunds : returns
    accounts ||--o{ transfers : sends
    merchants ||--o{ api_keys : has
    merchants ||--o{ webhooks : has
    webhooks ||--o{ webhook_deliveries : receives
    accounts ||--o{ audit_log : "acts in"
    accounts ||--o{ reconciliations : starts
```

`idempotency_keys` and `rate_limits` belong to no other table. A transaction points to its payment, transfer or
refund through `reference_id`. A unique pair (`kind`, `reference_id`) makes a second booking of the same event
impossible.

### Rules the database itself enforces

| Rule | How |
|---|---|
| Every transaction adds up to zero | constraint trigger, checked at commit |
| No wallet below zero | `CHECK (balance >= 0 OR kind = 'funding')` |
| Balance always equals its entries | only a trigger can change a balance, when an entry is written |
| Ledger and audit log cannot be changed | triggers refuse `UPDATE`, `DELETE` and `TRUNCATE`; the role has no such right either |
| A finished payment stays finished | trigger on state changes |
| Refunds never exceed the payment | `CHECK (refunded BETWEEN 0 AND amount)` |
| A refresh token works once | one unused token per session, unique index |

All amounts are whole paisa in `bigint`.

## Kavach database

```mermaid
erDiagram
    services ||--o{ windows : "measured every 5 s"
    runs |o--o{ windows : "planned workload"
    services ||--o{ weights : "cost of endpoints"
    services ||--o{ capacities : "safe rate per pod"
    services ||--o{ models : learns
    services ||--o{ trainings : "trained by"
    models ||--o{ forecasts : makes
    models |o--o{ decisions : informs
    services ||--o{ decisions : "decided for"
    decisions |o--o{ scalings : causes
```

`events` records who changed settings. No table here holds a name, an email, a token or an amount of money. Staff
appear only as an account number.

A model file can never be changed after it was saved: the role may update only its state. One unique index allows
a single champion per service and kind.

## Changing the structure

Each program has numbered SQL files in `migrations/`. They run once, in order and inside a transaction. A saved
file is never edited later; a change is a new file.

## Daily work

| Task | Command |
|---|---|
| Start PostgreSQL for development | `npm run database:up` |
| Save both databases of the cluster | `npm run cluster:backup` |
| Look inside, development | `docker compose exec postgres psql -U kavach_owner kavach_pay_db` |
| Look inside, cluster | `kubectl -n kavach-pay exec -it postgres-0 -- psql -U kavach_owner kavach_ai_db` |

pgAdmin was removed on 22 December 2026 ([ADR 0010](../adr/0010-two-databases-in-docker.md)).
