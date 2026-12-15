"""Apply numbered SQL files once, in order, one process at a time."""

import hashlib
from importlib.resources import files

import asyncpg

LOCK_ID = 0x4B41_5554  # any fixed number; only has to be the same in every process


class MigrationError(RuntimeError):
    pass


async def migrate(database_url: str) -> list[str]:
    folder = files("kavach_auth") / "migrations"
    scripts = sorted((f for f in folder.iterdir() if f.name.endswith(".sql")), key=lambda f: f.name)
    applied_now: list[str] = []
    conn = await asyncpg.connect(database_url)
    try:
        await conn.execute("SELECT pg_advisory_lock($1)", LOCK_ID)
        await conn.execute("CREATE SCHEMA IF NOT EXISTS auth")
        await conn.execute(
            """CREATE TABLE IF NOT EXISTS auth.schema_migrations (
                   name text PRIMARY KEY, checksum text NOT NULL,
                   applied_at timestamptz NOT NULL DEFAULT now())"""
        )
        rows = await conn.fetch("SELECT name, checksum FROM auth.schema_migrations")
        done = {r["name"]: r["checksum"] for r in rows}
        for script in scripts:
            sql = script.read_text(encoding="utf-8")
            checksum = hashlib.sha256(sql.encode()).hexdigest()
            if script.name in done:
                if done[script.name] != checksum:
                    raise MigrationError(f"{script.name} changed after it was applied")
                continue
            async with conn.transaction():
                await conn.execute(sql)
                await conn.execute(
                    "INSERT INTO auth.schema_migrations (name, checksum) VALUES ($1, $2)",
                    script.name,
                    checksum,
                )
            applied_now.append(script.name)
    finally:
        await conn.close()  # also releases the lock
    return applied_now


async def create_database(database_url: str) -> bool:
    """Create the database named in the URL if it is missing. For local setup only."""
    base, _, name = database_url.rpartition("/")
    name = name.split("?")[0]
    conn = await asyncpg.connect(f"{base}/postgres")
    try:
        if await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", name):
            return False
        quoted = '"' + name.replace('"', '""') + '"'
        await conn.execute(f"CREATE DATABASE {quoted}")
        return True
    finally:
        await conn.close()
