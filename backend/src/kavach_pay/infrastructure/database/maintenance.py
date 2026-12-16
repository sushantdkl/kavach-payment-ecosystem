"""Commands an operator runs by hand or on a schedule."""

import asyncpg

from .connection import Database


async def clean_up(database: Database) -> dict[str, int]:
    """Remove what has no further use. Financial records are never removed."""
    statements = {
        "rate_limits": "DELETE FROM auth.rate_limits WHERE expires_at <= now()",
        "sessions": """DELETE FROM auth.sessions WHERE expires_at < now() - interval '30 days'
                       OR revoked_at < now() - interval '30 days'""",
        "trusted_devices": "DELETE FROM auth.trusted_devices WHERE expires_at <= now()",
        "idempotency_keys": """DELETE FROM pay.idempotency_keys
                               WHERE created_at < now() - interval '7 days'""",
    }
    removed = {}
    async with database.connection() as conn:
        for name, sql in statements.items():
            removed[name] = int((await conn.execute(sql, timeout=60)).split()[-1])
    return removed


async def make_administrator(database_url: str, email: str) -> bool:
    """The first administrator cannot be chosen in the website, because nobody may choose yet."""
    conn = await asyncpg.connect(database_url)
    try:
        async with conn.transaction():
            account_id = await conn.fetchval(
                "UPDATE auth.accounts SET role = 'administrator' WHERE email = lower($1) "
                "RETURNING id",
                email,
            )
            if account_id:
                await conn.execute(
                    """INSERT INTO pay.audit_log (action, target, detail)
                       VALUES ('role_changed', $1, '{"to": "administrator", "by": "command"}')""",
                    f"account:{account_id}",
                )
        return account_id is not None
    finally:
        await conn.close()
