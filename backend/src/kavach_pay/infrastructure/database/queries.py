"""Every statement that only reads for display."""

import uuid
from datetime import datetime

from ...application.ports import Row
from .connection import Database

# Expiry is a fact about time, so it is worked out when read (domain/payments.py).
STATE = "CASE WHEN p.state = 'created' AND p.expires_at <= now() THEN 'expired' ELSE p.state END"

# The wallet is found first, so PostgreSQL reads only its entries (`entries_by_account`). Joined
# instead, it walked the whole ledger backwards looking for the newest entries of a wallet that had
# few or none: 1.7 s at 514,000 entries, and a page that did not load under load.
MOVEMENT = """
    SELECT e.id AS position, t.id, t.kind, e.amount, e.balance_after, t.note, t.created_at,
           coalesce(m.name, other.full_name, 'Sandbox funding') AS counterparty,
           p.reference AS payment_reference
    FROM pay.entries e
    JOIN pay.transactions t ON t.id = e.transaction_id
    JOIN pay.entries oe ON oe.transaction_id = t.id AND oe.id <> e.id
    JOIN pay.ledger_accounts oa ON oa.id = oe.account_id
    LEFT JOIN pay.merchants m ON m.id = oa.merchant_id
    LEFT JOIN auth.accounts other ON other.id = oa.account_id
    LEFT JOIN pay.refunds r ON t.kind = 'refund' AND r.id = t.reference_id
    LEFT JOIN pay.payments p
      ON p.id = CASE t.kind WHEN 'payment' THEN t.reference_id ELSE r.payment_id END
    WHERE e.account_id = (SELECT id FROM pay.ledger_accounts WHERE account_id = $1)"""

PAYMENT = f"""
    SELECT p.reference, p.amount, p.refunded, p.description, p.order_ref, {STATE} AS state,
           p.created_at, p.expires_at, p.completed_at, m.name AS merchant,
           payer.full_name AS payer
    FROM pay.payments p JOIN pay.merchants m ON m.id = p.merchant_id
    LEFT JOIN auth.accounts payer ON payer.id = p.payer_id"""

DAYS = """
    WITH days AS (SELECT generate_series(current_date - ($1::int - 1), current_date, '1 day')::date
                  AS day)"""

# Each check returns what disagrees and by how much. No rows means that the books agree.
CHECKS = {
    "unbalanced_transaction": """
        SELECT t.id::text AS subject, coalesce(sum(e.amount), 0)::bigint AS difference
        FROM pay.transactions t LEFT JOIN pay.entries e ON e.transaction_id = t.id
        GROUP BY t.id HAVING coalesce(sum(e.amount), 0) <> 0 OR count(e.id) < 2""",
    "balance_differs_from_entries": """
        SELECT a.id::text AS subject, (a.balance - coalesce(sum(e.amount), 0))::bigint AS difference
        FROM pay.ledger_accounts a LEFT JOIN pay.entries e ON e.account_id = a.id
        GROUP BY a.id HAVING a.balance <> coalesce(sum(e.amount), 0)""",
    "payment_differs_from_ledger": """
        SELECT p.reference AS subject, (p.amount - coalesce(sum(e.amount), 0))::bigint AS difference
        FROM pay.payments p
        LEFT JOIN pay.transactions t ON t.kind = 'payment' AND t.reference_id = p.id
        LEFT JOIN pay.entries e ON e.transaction_id = t.id AND e.amount > 0
        WHERE p.state = 'completed' OR t.id IS NOT NULL
        GROUP BY p.id HAVING p.amount <> coalesce(sum(e.amount), 0) OR p.state <> 'completed'""",
    "refund_differs_from_ledger": """
        SELECT p.reference AS subject,
               (p.refunded - coalesce(sum(e.amount), 0))::bigint AS difference
        FROM pay.payments p LEFT JOIN pay.refunds r ON r.payment_id = p.id
        LEFT JOIN pay.transactions t ON t.kind = 'refund' AND t.reference_id = r.id
        LEFT JOIN pay.entries e ON e.transaction_id = t.id AND e.amount > 0
        GROUP BY p.id HAVING p.refunded <> coalesce(sum(e.amount), 0)""",
    "transfer_differs_from_ledger": """
        SELECT f.id::text AS subject, (f.amount - coalesce(sum(e.amount), 0))::bigint AS difference
        FROM pay.transfers f
        LEFT JOIN pay.transactions t ON t.kind = 'transfer' AND t.reference_id = f.id
        LEFT JOIN pay.entries e ON e.transaction_id = t.id AND e.amount > 0
        GROUP BY f.id HAVING f.amount <> coalesce(sum(e.amount), 0)""",
}


class PostgresQueries:
    def __init__(self, database: Database) -> None:
        self._db = database

    async def _all(self, sql: str, *args) -> list[Row]:
        async with self._db.connection() as conn:
            return [dict(r) for r in await conn.fetch(sql, *args)]

    async def _one(self, sql: str, *args) -> Row | None:
        async with self._db.connection() as conn:
            row = await conn.fetchrow(sql, *args)
        return dict(row) if row else None

    async def wallet(self, account_id: uuid.UUID) -> Row:
        row = await self._one(
            """SELECT a.balance, (SELECT pay_id FROM auth.accounts WHERE id = $1) AS pay_id,
                 (SELECT coalesce(sum(e.amount), 0)::bigint FROM pay.entries e
                 JOIN pay.transactions t ON t.id = e.transaction_id
                 WHERE e.account_id = a.id AND t.kind = 'top_up'
                   AND e.created_at >= date_trunc('day', now())) AS topped_up_today
               FROM pay.ledger_accounts a WHERE a.account_id = $1""",
            account_id,
        )
        assert row is not None  # noqa: S101 - every account is created with a wallet
        return row

    async def transactions(
        self,
        account_id: uuid.UUID,
        before: int | None,
        limit: int,
        kind: str | None,
        incoming: bool = False,
    ) -> list[Row]:
        sql = f"""{MOVEMENT} AND ($2::bigint IS NULL OR e.id < $2)
                  AND ($4::text IS NULL OR t.kind = $4) AND (NOT $5 OR e.amount > 0)
                  ORDER BY e.id DESC LIMIT $3"""
        return await self._all(sql, account_id, before, limit, kind, incoming)

    async def transaction(self, account_id: uuid.UUID, transaction_id: uuid.UUID) -> Row | None:
        return await self._one(f"{MOVEMENT} AND t.id = $2", account_id, transaction_id)

    async def payment_for_payer(self, reference: str) -> Row | None:
        return await self._one(
            f"""SELECT p.reference, p.amount, p.description, {STATE} AS state, p.expires_at,
                       m.name AS merchant, m.category, m.status = 'approved' AS merchant_open
                FROM pay.payments p JOIN pay.merchants m ON m.id = p.merchant_id
                WHERE p.reference = $1""",
            reference,
        )

    async def merchant(self, merchant_id: uuid.UUID) -> Row:
        row = await self._one(
            """SELECT m.id, m.name, m.category, m.status, m.created_at, m.pay_id, a.balance,
                 (SELECT coalesce(sum(amount), 0)::bigint FROM pay.payments
                   WHERE merchant_id = m.id AND completed_at >= current_date) AS sales_today,
                 (SELECT count(*) FROM pay.payments
                   WHERE merchant_id = m.id AND completed_at >= current_date) AS payments_today
               FROM pay.merchants m JOIN pay.ledger_accounts a ON a.merchant_id = m.id
               WHERE m.id = $1""",
            merchant_id,
        )
        assert row is not None  # noqa: S101 - the caller has just read this merchant
        return row

    async def merchant_payments(
        self, merchant_id: uuid.UUID, before: datetime | None, limit: int, state: str | None
    ) -> list[Row]:
        sql = f"""{PAYMENT} WHERE p.merchant_id = $1
                  AND ($2::timestamptz IS NULL OR p.created_at < $2)
                  AND ($4::text IS NULL OR {STATE} = $4)
                  ORDER BY p.created_at DESC LIMIT $3"""
        return await self._all(sql, merchant_id, before, limit, state)

    async def merchant_payment(self, merchant_id: uuid.UUID, reference: str) -> Row | None:
        sql = f"{PAYMENT} WHERE p.merchant_id = $1 AND p.reference = $2"
        row = await self._one(sql, merchant_id, reference)
        if row:
            row["refunds"] = await self._all(
                """SELECT r.id, r.amount, r.reason, r.created_at FROM pay.refunds r
                   JOIN pay.payments p ON p.id = r.payment_id
                   WHERE p.reference = $1 ORDER BY r.created_at DESC""",
                reference,
            )
        return row

    async def merchant_report(self, merchant_id: uuid.UUID, days: int) -> list[Row]:
        return await self._all(
            f"""{DAYS}, sold AS (
                  SELECT completed_at::date AS day, count(*) AS n, sum(amount) AS total
                  FROM pay.payments WHERE merchant_id = $2
                    AND completed_at >= current_date - ($1::int - 1) GROUP BY 1),
                returned AS (
                  SELECT r.created_at::date AS day, sum(r.amount) AS total
                  FROM pay.refunds r JOIN pay.payments p ON p.id = r.payment_id
                  WHERE p.merchant_id = $2
                    AND r.created_at >= current_date - ($1::int - 1) GROUP BY 1)
                SELECT d.day, coalesce(s.n, 0) AS payments,
                       coalesce(s.total, 0)::bigint AS sales,
                       coalesce(r.total, 0)::bigint AS refunds
                FROM days d LEFT JOIN sold s ON s.day = d.day
                LEFT JOIN returned r ON r.day = d.day ORDER BY d.day""",
            days,
            merchant_id,
        )

    async def api_keys(self, merchant_id: uuid.UUID) -> list[Row]:
        return await self._all(
            """SELECT id, name, start, created_at FROM pay.api_keys
               WHERE merchant_id = $1 AND revoked_at IS NULL ORDER BY created_at DESC""",
            merchant_id,
        )

    async def webhooks(self, merchant_id: uuid.UUID) -> Row:
        hooks = await self._all(
            """SELECT id, url, created_at FROM pay.webhooks
               WHERE merchant_id = $1 AND removed_at IS NULL ORDER BY created_at DESC""",
            merchant_id,
        )
        deliveries = await self._all(
            """SELECT d.id, d.topic, d.payload, d.state, d.attempts, d.last_result, d.created_at,
                      w.url
               FROM pay.webhook_deliveries d JOIN pay.webhooks w ON w.id = d.webhook_id
               WHERE w.merchant_id = $1 ORDER BY d.created_at DESC LIMIT 25""",
            merchant_id,
        )
        return {"webhooks": hooks, "deliveries": deliveries}

    # Staff

    async def overview(self) -> Row:
        row = await self._one(
            """SELECT (SELECT count(*) FROM auth.accounts) AS customers,
                 (SELECT count(*) FROM pay.merchants WHERE status = 'approved') AS merchants,
                 (SELECT count(*) FROM pay.merchants WHERE status = 'pending') AS waiting_merchants,
                 (SELECT count(*) FROM pay.payments WHERE completed_at >= current_date)
                   AS payments_today,
                 (SELECT coalesce(sum(amount), 0)::bigint FROM pay.payments
                   WHERE completed_at >= current_date) AS volume_today,
                 (SELECT count(*) FROM pay.transfers WHERE created_at >= current_date)
                   AS transfers_today,
                 (SELECT coalesce(sum(balance), 0)::bigint FROM pay.ledger_accounts
                   WHERE kind <> 'funding') AS held"""
        )
        assert row is not None  # noqa: S101 - an aggregate always returns a row
        return row

    async def customers(self, search: str, limit: int, offset: int) -> list[Row]:
        return await self._all(
            """SELECT a.id, a.email, a.full_name, a.status, a.role, a.created_at, l.balance
               FROM auth.accounts a JOIN pay.ledger_accounts l ON l.account_id = a.id
               WHERE $1 = '' OR strpos(a.email, lower($1)) > 0
                  OR strpos(lower(a.full_name), lower($1)) > 0
               ORDER BY a.created_at DESC, a.id LIMIT $2 OFFSET $3""",
            search,
            limit,
            offset,
        )

    async def customer(self, account_id: uuid.UUID) -> Row | None:
        row = await self._one(
            """SELECT a.id, a.email, a.full_name, a.status, a.role, a.created_at, l.balance,
                      m.name AS merchant,
                      (SELECT count(*) FROM auth.sessions s WHERE s.account_id = a.id
                         AND s.revoked_at IS NULL AND s.expires_at > now()) AS sessions
               FROM auth.accounts a JOIN pay.ledger_accounts l ON l.account_id = a.id
               LEFT JOIN pay.merchants m ON m.owner_id = a.id WHERE a.id = $1""",
            account_id,
        )
        if row:
            row["transactions"] = await self.transactions(account_id, None, 10, None)
        return row

    async def merchants(self, status: str | None, limit: int, offset: int) -> list[Row]:
        return await self._all(
            """SELECT m.id, m.name, m.category, m.status, m.created_at, a.email AS owner,
                      l.balance
               FROM pay.merchants m JOIN auth.accounts a ON a.id = m.owner_id
               JOIN pay.ledger_accounts l ON l.merchant_id = m.id
               WHERE $1::text IS NULL OR m.status = $1
               ORDER BY m.status = 'pending' DESC, m.created_at DESC, m.id LIMIT $2 OFFSET $3""",
            status,
            limit,
            offset,
        )

    async def payments(
        self, state: str | None, search: str, before: datetime | None, limit: int
    ) -> list[Row]:
        sql = f"""{PAYMENT} WHERE ($1::text IS NULL OR {STATE} = $1)
                  AND ($2 = '' OR p.reference = $2 OR strpos(lower(m.name), lower($2)) > 0)
                  AND ($3::timestamptz IS NULL OR p.created_at < $3)
                  ORDER BY p.created_at DESC LIMIT $4"""
        return await self._all(sql, state, search, before, limit)

    async def platform_report(self, days: int) -> list[Row]:
        return await self._all(
            f"""{DAYS}, moved AS (
                  SELECT t.created_at::date AS day, t.kind, count(*) AS n, sum(e.amount) AS total
                  FROM pay.transactions t
                  JOIN pay.entries e ON e.transaction_id = t.id AND e.amount > 0
                  WHERE t.created_at >= current_date - ($1::int - 1) GROUP BY 1, 2)
                SELECT d.day,
                  coalesce(sum(n) FILTER (WHERE kind = 'payment'), 0)::bigint AS payments,
                  coalesce(sum(total) FILTER (WHERE kind = 'payment'), 0)::bigint AS volume,
                  coalesce(sum(n) FILTER (WHERE kind = 'transfer'), 0)::bigint AS transfers,
                  coalesce(sum(total) FILTER (WHERE kind = 'transfer'), 0)::bigint AS transferred,
                  coalesce(sum(total) FILTER (WHERE kind = 'refund'), 0)::bigint AS refunds,
                  coalesce(sum(total) FILTER (WHERE kind = 'top_up'), 0)::bigint AS added
                FROM days d LEFT JOIN moved m ON m.day = d.day GROUP BY d.day ORDER BY d.day""",
            days,
        )

    async def audit_log(self, before: int | None, limit: int) -> list[Row]:
        return await self._all(
            """SELECT l.id, l.action, l.target, l.detail, l.created_at,
                      coalesce(a.full_name, 'System') AS actor
               FROM pay.audit_log l LEFT JOIN auth.accounts a ON a.id = l.actor_id
               WHERE $1::bigint IS NULL OR l.id < $1 ORDER BY l.id DESC LIMIT $2""",
            before,
            limit,
        )

    async def reconciliations(self, limit: int) -> list[Row]:
        return await self._all(
            """SELECT r.id, r.findings, r.checked, r.created_at, a.full_name AS run_by
               FROM pay.reconciliations r LEFT JOIN auth.accounts a ON a.id = r.run_by
               ORDER BY r.created_at DESC LIMIT $1""",
            limit,
        )

    async def ledger_findings(self) -> tuple[list[Row], Row]:
        findings: list[Row] = []
        # One snapshot, so payments made while this runs cannot look like a disagreement.
        async with (
            self._db.connection() as conn,
            conn.transaction(isolation="repeatable_read", readonly=True),
        ):
            for name, sql in CHECKS.items():
                rows = await conn.fetch(f"{sql} LIMIT 100", timeout=60)
                findings += [{"check": name, **r} for r in rows]
            checked = await conn.fetchrow(
                """SELECT (SELECT count(*) FROM pay.transactions) AS transactions,
                          (SELECT count(*) FROM pay.entries) AS entries,
                          (SELECT count(*) FROM pay.ledger_accounts) AS accounts,
                          (SELECT coalesce(sum(balance), 0)::bigint FROM pay.ledger_accounts)
                            AS sum_of_all_balances"""
            )
        return findings, dict(checked)
