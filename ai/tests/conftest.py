"""Numbers made up here only check that code works. They live in a database that is deleted
after the tests, and never reach a model or a result of the study."""

import asyncio
import os
import uuid
from pathlib import Path

import asyncpg
import pytest
from dotenv import dotenv_values

from kavach_ai.infrastructure.persistence.migrate import create_database, migrate
from kavach_ai.infrastructure.persistence.store import Store, connect

ROOT = Path(__file__).parents[2]


def server_url() -> str:
    env = dotenv_values(ROOT / "backend" / ".env")
    url = os.environ.get("ADMIN_DATABASE_URL") or env.get("ADMIN_DATABASE_URL")
    if not url:
        pytest.exit("Set ADMIN_DATABASE_URL. These tests need a real PostgreSQL server.", 2)
    return url.rpartition("/")[0]


@pytest.fixture(scope="session")
def owner_url():
    name = f"kavach_ai_test_{uuid.uuid4().hex[:10]}"
    url = f"{server_url()}/{name}"

    async def drop() -> None:
        conn = await asyncpg.connect(f"{server_url()}/postgres")
        await conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        await conn.close()

    asyncio.run(create_database(url))
    try:
        asyncio.run(migrate(url, ROOT / "ai" / "migrations"))
        yield url
    finally:
        asyncio.run(drop())


@pytest.fixture
async def db(owner_url):
    conn = await asyncpg.connect(owner_url)
    await conn.execute("TRUNCATE kavach.services, kavach.runs, kavach.events CASCADE")
    yield conn
    await conn.close()


@pytest.fixture
async def store(db, owner_url):
    """With the rights of the application, not of the owner."""
    pool = await connect(f"{owner_url}?role=kavach_ai_app", "test")
    found = Store(pool)
    await found.add_service("pay")
    yield found
    await pool.close()
