# Payment system architecture

## What real providers do

| Practice | Evidence | What we adopt |
|---|---|---|
| Idempotency keys | Stripe stores the first result per key and rejects a reused key with different parameters | Same, stored in PostgreSQL in the payment transaction |
| Server-side confirmation | Khalti asks merchants to use its lookup API for final validation after the redirect | A redirect is never proof; merchants call `GET /payments/{id}` or verify a signed webhook |
| Immutable ledger | Stripe's Ledger cannot be edited, and state can be rebuilt by replaying it | Append-only entries; corrections are new entries |
| Webhooks may repeat or arrive out of order | Stripe documents both | Signed events with unique IDs; receivers de-duplicate |

Only public documentation informed this. eSewa's developer page could not be read during the review, so
nothing is claimed about it.

## Double-entry ledger

Every movement has equal debits and credits. A customer wallet is money we *owe* the customer, so it is a
liability: credits raise it. NPR 500.00 from Asha to a shop with a 1% fee, in paisa:

| Account | Debit | Credit |
|---|---:|---:|
| Asha's wallet (liability) | 50,000 | |
| Merchant payable (liability) | | 49,500 |
| Fee revenue (income) | | 500 |
| **Total** | **50,000** | **50,000** |

If any posting does not balance, the database rejects the transaction. Ellerman (1985) gives the
mathematics. Amounts are integers in paisa, because binary floating point cannot represent 0.10 exactly.

## Payment state machine

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PROCESSING: payer confirms
    CREATED --> EXPIRED: time limit passes
    CREATED --> CANCELLED: payer or merchant cancels
    PROCESSING --> COMPLETED: ledger posted
    PROCESSING --> FAILED: insufficient funds or rule
    COMPLETED --> PARTIALLY_REFUNDED: partial refund posted
    COMPLETED --> REFUNDED: full refund posted
    PARTIALLY_REFUNDED --> REFUNDED: remainder refunded
```

COMPLETED is written in the **same database transaction** as the ledger entries, so a payment can never be
complete without its money movement. Any transition not drawn is refused.

## Concurrency

Suppose two payments of 600 hit a balance of 1,000 together. Without protection both read 1,000 and both
succeed.

| Option | For | Against |
|---|---|---|
| `SELECT … FOR UPDATE` on balances, in account-ID order | Simple, predictable, no retry loop | Popular merchants queue on one row |
| `SERIALIZABLE` isolation | Protects rules we forgot | Every transaction must be retried on failure |

**Choice:** READ COMMITTED with ordered row locks, plus a `CHECK (balance >= 0)` constraint as a second
barrier. PostgreSQL's documentation recommends consistent lock order as the best defence against deadlock.
Contention on one busy merchant is a *database* limit that more pods cannot fix. It must be measured,
because it bounds what any autoscaler can achieve.

## Transactional outbox

A webhook must not be sent if the payment rolled back, and must not be lost if the process dies after
commit. The event row is inserted in the payment's own transaction, and a separate worker delivers it. The
worker can crash after sending and before marking, so delivery is *at least once* and receivers must be
idempotent.

## How many services?

| Component | Separate deployment? | Reason |
|---|---|---|
| Authentication | Yes, first | Password hashing is CPU-heavy, unlike the rest, so it has its own scaling behaviour |
| Wallet, ledger, payments | One service, separate modules | They must commit together |
| Webhook and notification worker | Yes | Scales on queue depth, not requests |
| Reporting | Decide later | Only if it measurably slows payments |
| Gateway | Ingress rules, not our own code | A custom gateway adds a hop and a bottleneck |

The drawing supplied with the brief lists nine boxes under the gateway. They are kept as **modules**. They
become separate deployments only when measurement shows different scaling needs.

## Pools and the scaling ceiling

Each replica holds database connections. With a pool of 10 and 10 replicas, 100 connections reach
PostgreSQL's default limit. Pool size × maximum replicas must stay below the limit with a margin, and this
is checked at deployment. PgBouncer is added only if that arithmetic fails.
