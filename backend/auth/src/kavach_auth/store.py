"""Every SQL statement the service runs. Nothing here holds a connection while hashing."""

import hashlib
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime

import asyncpg

from . import metrics
from .config import Settings


class EmailTaken(Exception):
    pass


class SessionEnded(Exception):
    """The session is unknown, expired, revoked, or its account is frozen."""


class TokenReused(SessionEnded):
    """A refresh token was presented twice, so someone holds a copy of it."""


@dataclass(frozen=True)
class Account:
    id: uuid.UUID
    email: str
    full_name: str
    status: str
    password_hash: str


def bucket(kind: str, value: str) -> bytes:
    """Limits are keyed by a hash, so this table never holds an email or an address."""
    return hashlib.sha256(f"{kind}:{value}".encode()).digest()


class Store:
    def __init__(self, pool: asyncpg.Pool, settings: Settings) -> None:
        self._pool = pool
        self._settings = settings
        metrics.DB_POOL.labels("open").set_function(pool.get_size)
        metrics.DB_POOL.labels("idle").set_function(pool.get_idle_size)

    @classmethod
    async def connect(cls, settings: Settings) -> "Store":
        pool = await asyncpg.create_pool(
            settings.database_url.get_secret_value(),
            min_size=1,
            max_size=settings.db_pool_size,
            command_timeout=settings.db_timeout_seconds,
            timeout=settings.db_timeout_seconds,
            server_settings={"application_name": "kavach-auth"},
        )
        return cls(pool, settings)

    async def close(self) -> None:
        await self._pool.close()

    @asynccontextmanager
    async def _connection(self):
        async with self._pool.acquire(timeout=self._settings.db_timeout_seconds) as conn:
            yield conn

    # Accounts

    async def create_account(self, email: str, full_name: str, password_hash: str) -> uuid.UUID:
        async with self._connection() as conn:
            try:
                return await conn.fetchval(
                    """INSERT INTO auth.accounts (email, full_name, password_hash)
                       VALUES ($1, $2, $3) RETURNING id""",
                    email,
                    full_name,
                    password_hash,
                )
            except asyncpg.UniqueViolationError as exc:
                raise EmailTaken from exc

    async def find_account(self, email: str) -> Account | None:
        async with self._connection() as conn:
            row = await conn.fetchrow(
                """SELECT id, email, full_name, status, password_hash
                   FROM auth.accounts WHERE email = $1""",
                email,
            )
        return Account(**row) if row else None

    async def replace_hash(self, account_id: uuid.UUID, old: str, new: str) -> None:
        async with self._connection() as conn:
            await conn.execute(
                """UPDATE auth.accounts SET password_hash = $3
                   WHERE id = $1 AND password_hash = $2""",
                account_id,
                old,
                new,
            )

    # Sessions

    async def open_session(
        self, account_id: uuid.UUID, token_hash: bytes, user_agent: str
    ) -> uuid.UUID:
        """Re-checks the account, which may have been frozen while the password was hashed."""
        async with self._connection() as conn, conn.transaction():
            session_id = await conn.fetchval(
                """INSERT INTO auth.sessions (account_id, user_agent, expires_at)
                   SELECT id, $2, now() + make_interval(days => $3)
                   FROM auth.accounts WHERE id = $1 AND status = 'active' RETURNING id""",
                account_id,
                user_agent,
                self._settings.session_days,
            )
            if session_id is None:
                raise SessionEnded
            await conn.execute(
                "INSERT INTO auth.refresh_tokens (token_hash, session_id) VALUES ($1, $2)",
                token_hash,
                session_id,
            )
        return session_id

    async def rotate(self, old_hash: bytes, new_hash: bytes) -> tuple[uuid.UUID, uuid.UUID]:
        """Exchange a refresh token. Returns (account, session)."""
        reused = False
        async with self._connection() as conn, conn.transaction():
            # The UPDATE below already lets only one caller spend a token. Locking the session
            # as well stops a refresh from overlapping a logout.
            row = await conn.fetchrow(
                """SELECT s.id, s.account_id, a.status,
                          s.revoked_at IS NULL AND s.expires_at > now() AS live
                   FROM auth.refresh_tokens t
                   JOIN auth.sessions s ON s.id = t.session_id
                   JOIN auth.accounts a ON a.id = s.account_id
                   WHERE t.token_hash = $1 FOR UPDATE OF s""",
                old_hash,
            )
            if row is None or not row["live"] or row["status"] != "active":
                raise SessionEnded
            spent = await conn.fetchval(
                """UPDATE auth.refresh_tokens SET used_at = now()
                   WHERE token_hash = $1 AND used_at IS NULL RETURNING true""",
                old_hash,
            )
            if spent:
                await conn.execute(
                    "INSERT INTO auth.refresh_tokens (token_hash, session_id) VALUES ($1, $2)",
                    new_hash,
                    row["id"],
                )
                await conn.execute(
                    "UPDATE auth.sessions SET last_used_at = now() WHERE id = $1", row["id"]
                )
            else:
                await self._revoke(conn, row["id"], "token_reuse")
                reused = True
        # Raised only after the transaction commits: raising inside would undo the revocation.
        if reused:
            raise TokenReused
        return row["account_id"], row["id"]

    async def live_session(
        self, account_id: uuid.UUID, session_id: uuid.UUID
    ) -> tuple[str, str, datetime]:
        async with self._connection() as conn:
            row = await conn.fetchrow(
                """SELECT a.email, a.full_name, s.expires_at
                   FROM auth.sessions s JOIN auth.accounts a ON a.id = s.account_id
                   WHERE s.id = $1 AND a.id = $2 AND a.status = 'active'
                     AND s.revoked_at IS NULL AND s.expires_at > now()""",
                session_id,
                account_id,
            )
        if row is None:
            raise SessionEnded
        return row["email"], row["full_name"], row["expires_at"]

    @staticmethod
    async def _revoke(conn, session_id: uuid.UUID, reason: str) -> None:
        await conn.execute(
            """UPDATE auth.sessions SET revoked_at = now(), revoke_reason = $2
               WHERE id = $1 AND revoked_at IS NULL""",
            session_id,
            reason,
        )

    async def revoke_session(self, session_id: uuid.UUID) -> None:
        async with self._connection() as conn:
            await self._revoke(conn, session_id, "logout")

    async def revoke_all(self, account_id: uuid.UUID) -> None:
        async with self._connection() as conn:
            await conn.execute(
                """UPDATE auth.sessions SET revoked_at = now(), revoke_reason = 'logout_everywhere'
                   WHERE account_id = $1 AND revoked_at IS NULL""",
                account_id,
            )

    # Limits

    async def count_attempt(self, key: bytes) -> tuple[int, int]:
        """Add one attempt. Returns (attempts in this window, seconds until it ends)."""
        async with self._connection() as conn:
            row = await conn.fetchrow(
                """INSERT INTO auth.rate_limits AS r (bucket, attempts, expires_at)
                   VALUES ($1, 1, now() + make_interval(secs => $2))
                   ON CONFLICT (bucket) DO UPDATE SET
                     attempts = CASE WHEN r.expires_at <= now() THEN 1 ELSE r.attempts + 1 END,
                     expires_at = CASE WHEN r.expires_at <= now()
                                       THEN excluded.expires_at ELSE r.expires_at END
                   RETURNING attempts, ceil(extract(epoch FROM expires_at - now()))::int AS wait""",
                key,
                float(self._settings.rate_window_seconds),
            )
        return row["attempts"], max(row["wait"], 1)

    async def forgive(self, account_key: bytes, address_key: bytes) -> None:
        """After a correct password: clear the account, give the address one attempt back.

        The address is not cleared, or attackers could reset it by logging in to their own account.
        """
        async with self._connection() as conn:
            await conn.execute("DELETE FROM auth.rate_limits WHERE bucket = $1", account_key)
            await conn.execute(
                """UPDATE auth.rate_limits SET attempts = greatest(attempts - 1, 0)
                   WHERE bucket = $1""",
                address_key,
            )

    async def clean_up(self) -> dict[str, int]:
        async with self._connection() as conn:
            limits = await conn.execute("DELETE FROM auth.rate_limits WHERE expires_at <= now()")
            sessions = await conn.execute(
                """DELETE FROM auth.sessions
                   WHERE expires_at < now() - interval '30 days'
                      OR revoked_at < now() - interval '30 days'"""
            )
        return {"rate_limits": int(limits.split()[-1]), "sessions": int(sessions.split()[-1])}
