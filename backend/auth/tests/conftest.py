"""Tests use a real PostgreSQL server and a database that exists only while they run."""

import asyncio
import os
import uuid
from pathlib import Path

import asyncpg
import httpx
import pytest
from dotenv import dotenv_values

from kavach_auth.app import create_app
from kavach_auth.config import Settings
from kavach_auth.migrate import create_database, migrate
from kavach_auth.tokens import generate_private_key

PASSWORD = "seven quiet rivers at dawn"


def server_url() -> str:
    env = dotenv_values(Path(__file__).parents[1] / ".env")
    url = os.environ.get("DATABASE_URL") or env.get("DATABASE_URL")
    if not url:
        pytest.exit("Set DATABASE_URL. These tests need a real PostgreSQL server.", 2)
    return url.rpartition("/")[0]


@pytest.fixture(scope="session")
def private_key() -> str:
    return generate_private_key().decode()


@pytest.fixture(scope="session")
def database_url():
    name = f"kavach_test_{uuid.uuid4().hex[:10]}"
    url = f"{server_url()}/{name}"

    async def drop() -> None:
        conn = await asyncpg.connect(f"{server_url()}/postgres")
        await conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        await conn.close()

    asyncio.run(create_database(url))
    try:
        asyncio.run(migrate(url))
        yield url
    finally:
        asyncio.run(drop())


@pytest.fixture
def make_settings(database_url, private_key):
    def make(**changes) -> Settings:
        values = {"database_url": database_url, "jwt_private_key": private_key}
        return Settings(_env_file=None, **{**values, "jwt_private_key_file": None, **changes})

    return make


@pytest.fixture
async def db(database_url):
    conn = await asyncpg.connect(database_url)
    await conn.execute("TRUNCATE auth.accounts, auth.sessions, auth.refresh_tokens")
    await conn.execute("TRUNCATE auth.rate_limits")
    yield conn
    await conn.close()


@pytest.fixture
async def start(db, make_settings):
    """Start the application, with any settings changed. Returns an HTTP client."""
    running = []

    async def run(**changes) -> httpx.AsyncClient:
        app = create_app(make_settings(**changes))
        life = app.router.lifespan_context(app)
        await life.__aenter__()
        transport = httpx.ASGITransport(app=app, client=("192.0.2.1", 1))
        client = httpx.AsyncClient(transport=transport, base_url="http://auth")
        client.app = app
        running.append((client, life))
        return client

    yield run
    for client, life in running:
        await client.aclose()
        await life.__aexit__(None, None, None)


@pytest.fixture
async def api(start):
    return await start()


async def register(api, email="asha@example.com", password=PASSWORD, **extra):
    body = {"email": email, "full_name": "Asha Gurung", "password": password, **extra}
    return await api.post("/v1/auth/register", json=body)


async def login(api, email="asha@example.com", password=PASSWORD, **options):
    return await api.post("/v1/auth/login", json={"email": email, "password": password}, **options)


def bearer(tokens: dict) -> dict:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture
async def signed_in(api):
    assert (await register(api)).status_code == 201
    return (await login(api)).json()
