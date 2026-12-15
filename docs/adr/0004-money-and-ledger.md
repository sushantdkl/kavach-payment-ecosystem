# 0004 — Integer paisa and an append-only double-entry ledger

**Status:** accepted, 2026-12-15

**Decision.** Amounts are `BIGINT` paisa. Each ledger transaction holds two or more entries whose debits
equal credits, checked by a deferred constraint trigger at commit. A balance row per account is updated in
the same transaction for speed and can be rebuilt from the entries. Corrections are new reversing
transactions.

**Concurrency.** READ COMMITTED, balance rows locked in ascending account ID, and `CHECK (balance >= 0)` on
customer wallets.

**Alternatives.** `NUMERIC` (exact but slower, and fractions of a paisa have no meaning); floating point
(not exact); summing entries on each read (slows as history grows); SERIALIZABLE (revisit if a rule is
found that locks cannot protect).

**Consequence.** Reconciliation is one query: rebuilt balances must equal stored balances.
