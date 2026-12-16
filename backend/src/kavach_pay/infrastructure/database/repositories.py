"""Every statement that changes data."""

import hashlib
import uuid

import asyncpg

from ...application.ports import Row
from ...domain.accounts import Account, Role
from ...domain.ledger import LedgerAccount, Posting
from ...domain.merchants import Merchant, MerchantStatus
from ...domain.payments import Payment, State

ACCOUNT = "id, email, full_name, status, role, password_hash, pay_id"
MERCHANT = "id, owner_id, name, category, status, pay_id"


def _account(row: asyncpg.Record | None) -> Account | None:
    return Account(**{**row, "role": Role(row["role"])}) if row else None


def _merchant(row: asyncpg.Record | None) -> Merchant | None:
    return Merchant(**{**row, "status": MerchantStatus(row["status"])}) if row else None


class Repository:
    def __init__(self, conn: asyncpg.Connection) -> None:
        self.conn = conn


class Accounts(Repository):
    async def add(self, email: str, full_name: str, password_hash: str) -> uuid.UUID | None:
        return await self.conn.fetchval(
            """INSERT INTO auth.accounts (email, full_name, password_hash) VALUES ($1, $2, $3)
               ON CONFLICT (email) DO NOTHING RETURNING id""",
            email,
            full_name,
            password_hash,
        )

    async def by_email(self, email: str) -> Account | None:
        sql = f"SELECT {ACCOUNT} FROM auth.accounts WHERE email = $1"
        return _account(await self.conn.fetchrow(sql, email))

    async def by_id(self, account_id: uuid.UUID, lock: bool = False) -> Account | None:
        sql = f"SELECT {ACCOUNT} FROM auth.accounts WHERE id = $1"
        return _account(await self.conn.fetchrow(sql + " FOR UPDATE" * lock, account_id))

    async def set_hash(self, account_id: uuid.UUID, old: str, new: str) -> None:
        sql = "UPDATE auth.accounts SET password_hash = $3 WHERE id = $1 AND password_hash = $2"
        await self.conn.execute(sql, account_id, old, new)

    async def set_status(self, account_id: uuid.UUID, status: str) -> None:
        sql = "UPDATE auth.accounts SET status = $2 WHERE id = $1"
        await self.conn.execute(sql, account_id, status)

    async def set_role(self, account_id: uuid.UUID, role: Role) -> None:
        await self.conn.execute(
            "UPDATE auth.accounts SET role = $2 WHERE id = $1", account_id, role
        )

    async def by_pay_id(self, pay_id: str) -> Account | None:
        sql = f"SELECT {ACCOUNT} FROM auth.accounts WHERE pay_id = $1"
        return _account(await self.conn.fetchrow(sql, pay_id))

    async def keep_recovery_code(self, account_id: uuid.UUID, hash_: bytes) -> None:
        await self.conn.execute(
            """INSERT INTO auth.recovery_codes (account_id, code_hash) VALUES ($1, $2)
               ON CONFLICT (account_id) DO UPDATE
               SET code_hash = excluded.code_hash, created_at = now()""",
            account_id,
            hash_,
        )

    async def spend_recovery_code(self, email: str, hash_: bytes) -> Account | None:
        return _account(
            await self.conn.fetchrow(
                f"""WITH spent AS (DELETE FROM auth.recovery_codes c USING auth.accounts a
                      WHERE a.id = c.account_id AND a.email = $1 AND c.code_hash = $2
                      RETURNING c.account_id)
                    SELECT {ACCOUNT} FROM auth.accounts
                    WHERE id IN (SELECT account_id FROM spent)""",
                email,
                hash_,
            )
        )

    async def security(self, account_id: uuid.UUID) -> Row:
        row = await self.conn.fetchrow(
            """SELECT p.account_id IS NOT NULL AS pin, p.changed_at AS pin_changed_at,
                      coalesce(p.failures, 0) AS failures,
                      CASE WHEN p.locked_until > now() THEN p.locked_until END AS locked_until,
                      c.created_at AS recovery_code_at,
                      (SELECT count(*) FROM auth.trusted_devices d
                        WHERE d.account_id = a.id AND d.expires_at > now()) AS trusted_devices
               FROM auth.accounts a LEFT JOIN auth.pins p ON p.account_id = a.id
               LEFT JOIN auth.recovery_codes c ON c.account_id = a.id WHERE a.id = $1""",
            account_id,
        )
        return dict(row)


class Pins(Repository):
    async def keep(self, account_id: uuid.UUID, pin_hash: str) -> None:
        await self.conn.execute(
            """INSERT INTO auth.pins (account_id, pin_hash) VALUES ($1, $2)
               ON CONFLICT (account_id) DO UPDATE SET pin_hash = excluded.pin_hash, failures = 0,
                 locked_until = NULL, changed_at = now()""",
            account_id,
            pin_hash,
        )

    async def count_try(self, account_id: uuid.UUID, most: int) -> Row | None:
        row = await self.conn.fetchrow(
            """UPDATE auth.pins SET failures = failures + 1
               WHERE account_id = $1 AND failures < $2
                 AND (locked_until IS NULL OR locked_until <= now())
               RETURNING pin_hash, failures""",
            account_id,
            most,
        )
        return dict(row) if row else None

    async def lock(self, account_id: uuid.UUID, minutes: int) -> None:
        sql = "UPDATE auth.pins SET locked_until = now() + make_interval(mins => $2) "
        await self.conn.execute(sql + "WHERE account_id = $1", account_id, minutes)

    async def state(self, account_id: uuid.UUID) -> Row | None:
        row = await self.conn.fetchrow(
            """SELECT failures, greatest(ceil(extract(epoch FROM locked_until - now())), 1)::int
                      AS wait FROM auth.pins WHERE account_id = $1""",
            account_id,
        )
        return dict(row) if row else None

    async def forget_tries(self, account_id: uuid.UUID) -> None:
        sql = "UPDATE auth.pins SET failures = 0, locked_until = NULL WHERE account_id = $1"
        await self.conn.execute(sql, account_id)


class Devices(Repository):
    async def trust(self, account_id: uuid.UUID, hash_: bytes, days: int) -> None:
        await self.conn.execute(
            """INSERT INTO auth.trusted_devices (token_hash, account_id, expires_at)
               VALUES ($2, $1, now() + make_interval(days => $3))""",
            account_id,
            hash_,
            days,
        )

    async def owner(self, hash_: bytes) -> Account | None:
        columns = ", ".join(f"a.{c}" for c in ACCOUNT.split(", "))
        return _account(
            await self.conn.fetchrow(
                f"""SELECT {columns} FROM auth.trusted_devices d
                    JOIN auth.accounts a ON a.id = d.account_id
                    WHERE d.token_hash = $1 AND d.expires_at > now()""",
                hash_,
            )
        )

    async def forget(self, hash_: bytes) -> None:
        await self.conn.execute("DELETE FROM auth.trusted_devices WHERE token_hash = $1", hash_)

    async def forget_all(self, account_id: uuid.UUID) -> None:
        sql = "DELETE FROM auth.trusted_devices WHERE account_id = $1"
        await self.conn.execute(sql, account_id)


class Sessions(Repository):
    async def open(
        self, account_id: uuid.UUID, token_hash: bytes, agent: str, days: int
    ) -> uuid.UUID | None:
        session_id = await self.conn.fetchval(
            """INSERT INTO auth.sessions (account_id, user_agent, expires_at)
               SELECT id, $2, now() + make_interval(days => $3)
               FROM auth.accounts WHERE id = $1 AND status = 'active' RETURNING id""",
            account_id,
            agent,
            days,
        )
        if session_id:
            await self._add_token(token_hash, session_id)
        return session_id

    async def _add_token(self, token_hash: bytes, session_id: uuid.UUID) -> None:
        sql = "INSERT INTO auth.refresh_tokens (token_hash, session_id) VALUES ($1, $2)"
        await self.conn.execute(sql, token_hash, session_id)

    async def spend(
        self, old: bytes, new: bytes, idle_hours: int
    ) -> tuple[str, uuid.UUID, uuid.UUID] | None:
        # The UPDATE below already lets only one caller spend a token. Locking the session as
        # well stops a refresh from overlapping a logout.
        row = await self.conn.fetchrow(
            """SELECT s.id, s.account_id,
                      a.status = 'active' AND s.revoked_at IS NULL AND s.expires_at > now()
                        AND s.last_used_at > now() - make_interval(hours => $2) AS live
               FROM auth.refresh_tokens t
               JOIN auth.sessions s ON s.id = t.session_id
               JOIN auth.accounts a ON a.id = s.account_id
               WHERE t.token_hash = $1 FOR UPDATE OF s""",
            old,
            idle_hours,
        )
        if row is None or not row["live"]:
            return None
        spent = await self.conn.fetchval(
            """UPDATE auth.refresh_tokens SET used_at = now()
               WHERE token_hash = $1 AND used_at IS NULL RETURNING true""",
            old,
        )
        if not spent:
            # Presented twice, so someone holds a copy. End the session for everyone.
            await self.revoke(row["account_id"], row["id"], "token_reuse")
            return "reused", row["account_id"], row["id"]
        await self._add_token(new, row["id"])
        await self.conn.execute(
            "UPDATE auth.sessions SET last_used_at = now() WHERE id = $1", row["id"]
        )
        return "ok", row["account_id"], row["id"]

    async def live(self, account_id: uuid.UUID, session_id: uuid.UUID) -> Row | None:
        row = await self.conn.fetchrow(
            """SELECT a.email, a.full_name, a.role, s.expires_at
               FROM auth.sessions s JOIN auth.accounts a ON a.id = s.account_id
               WHERE s.id = $1 AND a.id = $2 AND a.status = 'active'
                 AND s.revoked_at IS NULL AND s.expires_at > now()""",
            session_id,
            account_id,
        )
        return dict(row) if row else None

    async def revoke(self, account_id: uuid.UUID, session_id: uuid.UUID, reason: str) -> bool:
        return bool(
            await self.conn.fetchval(
                """UPDATE auth.sessions SET revoked_at = now(), revoke_reason = $3
                   WHERE id = $2 AND account_id = $1 AND revoked_at IS NULL RETURNING true""",
                account_id,
                session_id,
                reason,
            )
        )

    async def revoke_all(
        self, account_id: uuid.UUID, reason: str, keep: uuid.UUID | None = None
    ) -> None:
        await self.conn.execute(
            """UPDATE auth.sessions SET revoked_at = now(), revoke_reason = $2
               WHERE account_id = $1 AND revoked_at IS NULL AND id IS DISTINCT FROM $3""",
            account_id,
            reason,
            keep,
        )

    async def list_live(self, account_id: uuid.UUID) -> list[Row]:
        rows = await self.conn.fetch(
            """SELECT id, user_agent, created_at, last_used_at FROM auth.sessions
               WHERE account_id = $1 AND revoked_at IS NULL AND expires_at > now()
               ORDER BY last_used_at DESC LIMIT 50""",
            account_id,
        )
        return [dict(r) for r in rows]


class Limits(Repository):
    """Keyed by a hash, so this table never holds an email or an address."""

    @staticmethod
    def _bucket(key: str) -> bytes:
        return hashlib.sha256(key.encode()).digest()

    async def count(self, key: str, window_seconds: int) -> tuple[int, int]:
        row = await self.conn.fetchrow(
            """INSERT INTO auth.rate_limits AS r (bucket, attempts, expires_at)
               VALUES ($1, 1, now() + make_interval(secs => $2))
               ON CONFLICT (bucket) DO UPDATE SET
                 attempts = CASE WHEN r.expires_at <= now() THEN 1 ELSE r.attempts + 1 END,
                 expires_at = CASE WHEN r.expires_at <= now()
                                   THEN excluded.expires_at ELSE r.expires_at END
               RETURNING attempts, ceil(extract(epoch FROM expires_at - now()))::int AS wait""",
            self._bucket(key),
            float(window_seconds),
        )
        return row["attempts"], max(row["wait"], 1)

    async def clear(self, key: str) -> None:
        sql = "DELETE FROM auth.rate_limits WHERE bucket = $1"
        await self.conn.execute(sql, self._bucket(key))

    async def give_back(self, key: str) -> None:
        await self.conn.execute(
            "UPDATE auth.rate_limits SET attempts = greatest(attempts - 1, 0) WHERE bucket = $1",
            self._bucket(key),
        )


class Ledger(Repository):
    async def open_wallet(self, account_id: uuid.UUID) -> None:
        await self.conn.execute(
            "INSERT INTO pay.ledger_accounts (kind, account_id) VALUES ('wallet', $1)", account_id
        )

    async def open_merchant(self, merchant_id: uuid.UUID) -> None:
        sql = "INSERT INTO pay.ledger_accounts (kind, merchant_id) VALUES ('merchant', $1)"
        await self.conn.execute(sql, merchant_id)

    async def wallet_of(self, account_id: uuid.UUID) -> uuid.UUID:
        sql = "SELECT id FROM pay.ledger_accounts WHERE account_id = $1"
        return await self.conn.fetchval(sql, account_id)

    async def merchant_account(self, merchant_id: uuid.UUID) -> uuid.UUID:
        sql = "SELECT id FROM pay.ledger_accounts WHERE merchant_id = $1"
        return await self.conn.fetchval(sql, merchant_id)

    async def funding_account(self) -> uuid.UUID:
        sql = "SELECT id FROM pay.ledger_accounts WHERE kind = 'funding'"
        return await self.conn.fetchval(sql)

    async def lock(self, *ids: uuid.UUID) -> list[LedgerAccount]:
        rows = await self.conn.fetch("SELECT * FROM pay.lock_accounts($1)", list(ids))
        return [LedgerAccount(r["id"], r["balance"], r["kind"] == "funding") for r in rows]

    async def post(self, posting: Posting) -> uuid.UUID:
        transaction_id = await self.conn.fetchval(
            """INSERT INTO pay.transactions (kind, reference_id, note)
               VALUES ($1, $2, $3) RETURNING id""",
            posting.kind,
            posting.reference,
            posting.note[:200],
        )
        await self.conn.executemany(
            """INSERT INTO pay.entries (transaction_id, account_id, amount, balance_after)
               VALUES ($1, $2, $3, $4)""",
            [(transaction_id, e.account_id, e.amount, e.balance_after) for e in posting.entries],
        )
        return transaction_id

    async def topped_up_today(self, account_id: uuid.UUID) -> int:
        return await self.conn.fetchval(
            """SELECT coalesce(sum(e.amount), 0)::bigint
               FROM pay.entries e
               JOIN pay.transactions t ON t.id = e.transaction_id
               JOIN pay.ledger_accounts a ON a.id = e.account_id
               WHERE a.account_id = $1 AND t.kind = 'top_up'
                 AND e.created_at >= date_trunc('day', now())""",
            account_id,
        )


class Payments(Repository):
    async def add(self, payment: Payment, order_ref: str, created_by: uuid.UUID | None) -> None:
        await self.conn.execute(
            """INSERT INTO pay.payments
                 (id, reference, merchant_id, amount, description, order_ref, expires_at)
               VALUES ($1, $2, $3, $4, $5, $6, $7)""",
            payment.id,
            payment.reference,
            payment.merchant_id,
            payment.amount,
            payment.description,
            order_ref,
            payment.expires_at,
        )

    async def by_reference(self, reference: str, lock: bool = False) -> Payment | None:
        sql = """SELECT id, reference, merchant_id, amount, description, state, expires_at,
                        payer_id, refunded FROM pay.payments WHERE reference = $1"""
        row = await self.conn.fetchrow(sql + " FOR UPDATE" * lock, reference)
        return Payment(**{**row, "state": State(row["state"])}) if row else None

    async def complete(self, payment_id: uuid.UUID, payer_id: uuid.UUID) -> None:
        await self.conn.execute(
            """UPDATE pay.payments SET state = 'completed', payer_id = $2, completed_at = now()
               WHERE id = $1""",
            payment_id,
            payer_id,
        )

    async def cancel(self, payment_id: uuid.UUID) -> None:
        sql = "UPDATE pay.payments SET state = 'cancelled' WHERE id = $1"
        await self.conn.execute(sql, payment_id)

    async def add_refund(
        self,
        refund_id: uuid.UUID,
        payment_id: uuid.UUID,
        amount: int,
        reason: str,
        by: uuid.UUID | None,
    ) -> None:
        await self.conn.execute(
            """INSERT INTO pay.refunds (id, payment_id, amount, reason, created_by)
               VALUES ($1, $2, $3, $4, $5)""",
            refund_id,
            payment_id,
            amount,
            reason,
            by,
        )
        sql = "UPDATE pay.payments SET refunded = refunded + $2 WHERE id = $1"
        await self.conn.execute(sql, payment_id, amount)

    async def add_transfer(
        self, transfer_id: uuid.UUID, sender: uuid.UUID, receiver: uuid.UUID, amount: int, note: str
    ) -> None:
        await self.conn.execute(
            """INSERT INTO pay.transfers (id, sender_id, receiver_id, amount, note)
               VALUES ($1, $2, $3, $4, $5)""",
            transfer_id,
            sender,
            receiver,
            amount,
            note,
        )


class Merchants(Repository):
    async def add(self, owner_id: uuid.UUID, name: str, category: str) -> uuid.UUID | None:
        return await self.conn.fetchval(
            """INSERT INTO pay.merchants (owner_id, name, category) VALUES ($1, $2, $3)
               ON CONFLICT (owner_id) DO NOTHING RETURNING id""",
            owner_id,
            name,
            category,
        )

    async def by_owner(self, owner_id: uuid.UUID) -> Merchant | None:
        sql = f"SELECT {MERCHANT} FROM pay.merchants WHERE owner_id = $1"
        return _merchant(await self.conn.fetchrow(sql, owner_id))

    async def by_id(self, merchant_id: uuid.UUID, lock: bool = False) -> Merchant | None:
        sql = f"SELECT {MERCHANT} FROM pay.merchants WHERE id = $1"
        return _merchant(await self.conn.fetchrow(sql + " FOR UPDATE" * lock, merchant_id))

    async def by_pay_id(self, pay_id: str) -> Merchant | None:
        sql = f"SELECT {MERCHANT} FROM pay.merchants WHERE pay_id = $1"
        return _merchant(await self.conn.fetchrow(sql, pay_id))

    async def set_status(
        self, merchant_id: uuid.UUID, status: MerchantStatus, by: uuid.UUID
    ) -> None:
        await self.conn.execute(
            """UPDATE pay.merchants SET status = $2, decided_by = $3, decided_at = now()
               WHERE id = $1""",
            merchant_id,
            status,
            by,
        )

    async def _hold(self, merchant_id: uuid.UUID) -> None:
        """Makes "no more than N" true even when two requests arrive together."""
        await self.conn.execute("SELECT 1 FROM pay.merchants WHERE id = $1 FOR UPDATE", merchant_id)

    async def add_key(
        self, merchant_id: uuid.UUID, name: str, start: str, hash_: bytes, most: int
    ) -> Row | None:
        await self._hold(merchant_id)
        row = await self.conn.fetchrow(
            """INSERT INTO pay.api_keys (merchant_id, name, start, key_hash)
               SELECT $1, $2, $3, $4 WHERE (SELECT count(*) FROM pay.api_keys
                 WHERE merchant_id = $1 AND revoked_at IS NULL) < $5
               RETURNING id, name, start, created_at""",
            merchant_id,
            name,
            start,
            hash_,
            most,
        )
        return dict(row) if row else None

    async def by_key(self, hash_: bytes) -> Merchant | None:
        return _merchant(
            await self.conn.fetchrow(
                """SELECT m.id, m.owner_id, m.name, m.category, m.status, m.pay_id
                   FROM pay.api_keys k JOIN pay.merchants m ON m.id = k.merchant_id
                   JOIN auth.accounts a ON a.id = m.owner_id
                   WHERE k.key_hash = $1 AND k.revoked_at IS NULL AND a.status = 'active'""",
                hash_,
            )
        )

    async def revoke_key(self, merchant_id: uuid.UUID, key_id: uuid.UUID) -> bool:
        return bool(
            await self.conn.fetchval(
                """UPDATE pay.api_keys SET revoked_at = now()
                   WHERE id = $2 AND merchant_id = $1 AND revoked_at IS NULL RETURNING true""",
                merchant_id,
                key_id,
            )
        )

    async def add_webhook(self, merchant_id: uuid.UUID, url: str, most: int) -> Row | None:
        await self._hold(merchant_id)
        row = await self.conn.fetchrow(
            """INSERT INTO pay.webhooks (merchant_id, url)
               SELECT $1, $2 WHERE (SELECT count(*) FROM pay.webhooks
                 WHERE merchant_id = $1 AND removed_at IS NULL) < $3
               RETURNING id, url, created_at""",
            merchant_id,
            url,
            most,
        )
        return dict(row) if row else None

    async def remove_webhook(self, merchant_id: uuid.UUID, webhook_id: uuid.UUID) -> bool:
        return bool(
            await self.conn.fetchval(
                """UPDATE pay.webhooks SET removed_at = now()
                   WHERE id = $2 AND merchant_id = $1 AND removed_at IS NULL RETURNING true""",
                merchant_id,
                webhook_id,
            )
        )


class Records(Repository):
    async def claim_key(self, owner_id: uuid.UUID, key: str, fingerprint: bytes) -> Row | None:
        # If another request holds the same key, this waits until that request is finished.
        new = await self.conn.fetchval(
            """INSERT INTO pay.idempotency_keys (owner_id, key, fingerprint) VALUES ($1, $2, $3)
               ON CONFLICT DO NOTHING RETURNING true""",
            owner_id,
            key,
            fingerprint,
        )
        if new:
            return None
        sql = "SELECT fingerprint, reply FROM pay.idempotency_keys WHERE owner_id = $1 AND key = $2"
        return dict(await self.conn.fetchrow(sql, owner_id, key))

    async def keep_reply(self, owner_id: uuid.UUID, key: str, reply: Row) -> None:
        sql = "UPDATE pay.idempotency_keys SET reply = $3 WHERE owner_id = $1 AND key = $2"
        await self.conn.execute(sql, owner_id, key, reply)

    async def audit(
        self, actor: uuid.UUID | None, action: str, target: str, detail: Row | None = None
    ) -> None:
        sql = "INSERT INTO pay.audit_log (actor_id, action, target, detail) VALUES ($1, $2, $3, $4)"
        await self.conn.execute(sql, actor, action, target, detail or {})

    async def save_reconciliation(self, by: uuid.UUID, findings: list[Row], checked: Row) -> Row:
        row = await self.conn.fetchrow(
            """INSERT INTO pay.reconciliations (run_by, findings, checked) VALUES ($1, $2, $3)
               RETURNING id, findings, checked, created_at""",
            by,
            findings,
            checked,
        )
        return dict(row)

    async def announce(self, merchant_id: uuid.UUID, topic: str, payload: Row) -> None:
        await self.conn.execute(
            """INSERT INTO pay.webhook_deliveries (webhook_id, topic, payload)
               SELECT id, $2, $3 FROM pay.webhooks WHERE merchant_id = $1 AND removed_at IS NULL""",
            merchant_id,
            topic,
            payload,
        )


class PostgresUnitOfWork:
    def __init__(self, conn: asyncpg.Connection) -> None:
        self.accounts = Accounts(conn)
        self.pins = Pins(conn)
        self.devices = Devices(conn)
        self.sessions = Sessions(conn)
        self.limits = Limits(conn)
        self.ledger = Ledger(conn)
        self.payments = Payments(conn)
        self.merchants = Merchants(conn)
        self.records = Records(conn)
