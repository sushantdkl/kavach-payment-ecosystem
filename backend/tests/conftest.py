"""Tests use a real PostgreSQL server and a database that exists only while they run."""

import asyncio
import os
import uuid
from pathlib import Path

import asyncpg
import httpx
import pytest
from dotenv import dotenv_values

from kavach_pay.bootstrap.config import Settings
from kavach_pay.bootstrap.container import create_app
from kavach_pay.infrastructure.database.migrate import create_database, migrate
from kavach_pay.infrastructure.security.tokens import generate_private_key

PASSWORD = "seven quiet rivers at dawn"
PIN = "2580"


def server_url() -> str:
    env = dotenv_values(Path(__file__).parents[1] / ".env")
    url = os.environ.get("ADMIN_DATABASE_URL") or env.get("ADMIN_DATABASE_URL")
    if not url:
        pytest.exit("Set ADMIN_DATABASE_URL. These tests need a real PostgreSQL server.", 2)
    return url.rpartition("/")[0]


@pytest.fixture(scope="session")
def private_key() -> str:
    return generate_private_key().decode()


@pytest.fixture(scope="session")
def owner_url():
    """A new database, owned by the administrator."""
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


@pytest.fixture(scope="session")
def database_url(owner_url):
    """The same database as the application sees it: with the restricted role's rights."""
    return f"{owner_url}?role=kavach_pay_app"


@pytest.fixture
def make_settings(database_url, private_key):
    def make(**changes) -> Settings:
        values = {"database_url": database_url, "jwt_private_key": private_key}
        values |= {"webhook_key": "test webhook key, 32 characters or more", "pod_name": "pod-test"}
        values |= {"pin_key": "test pin key, also 32 characters or more"}
        return Settings(_env_file=None, **{**values, "jwt_private_key_file": None, **changes})

    return make


@pytest.fixture
async def db(owner_url):
    """An empty database, seen with the owner's rights."""
    conn = await asyncpg.connect(owner_url)
    # Financial tables refuse to be emptied. Only an owner can switch that rule off.
    await conn.execute("SET session_replication_role = replica")
    await conn.execute("TRUNCATE auth.accounts, auth.rate_limits, pay.transactions CASCADE")
    await conn.execute("INSERT INTO pay.ledger_accounts (kind) VALUES ('funding')")
    await conn.execute("SET session_replication_role = DEFAULT")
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


class Person:
    """A signed-in customer, as the website's server sees them."""

    def __init__(self, api, email: str, tokens: dict) -> None:
        self.api, self.email, self.headers = api, email, bearer(tokens)

    async def get(self, path: str, **options):
        return await self.api.get(path, headers=self.headers, **options)

    async def send(self, method: str, path: str, body=None, key: str | None = None):
        headers = {**self.headers, "Idempotency-Key": key or uuid.uuid4().hex}
        return await self.api.request(method, path, json=body, headers=headers)

    async def post(self, path: str, body=None, key: str | None = None):
        return await self.send("POST", path, body, key)

    async def pay(self, reference: str, amount: int = 250_00, pin: str = PIN, key=None):
        """Pays a shop's request, as the checkout page does."""
        return await self.post(f"/v1/payments/{reference}/pay", {"amount": amount, "pin": pin}, key)

    async def balance(self) -> int:
        return (await self.get("/v1/wallet")).json()["balance"]


@pytest.fixture
async def person(api, db):
    async def make(name: str, money: int = 0, role: str | None = None) -> Person:
        email = f"{name}@example.com"
        assert (
            await register(api, email=email, full_name=name.title(), pin=PIN)
        ).status_code == 201
        if role:
            await db.execute("UPDATE auth.accounts SET role = $2 WHERE email = $1", email, role)
        who = Person(api, email, (await login(api, email=email)).json())
        if money:
            assert (await who.post("/v1/wallet/top-ups", {"amount": money})).status_code == 201
        return who

    return make


@pytest.fixture
async def shop(person, db):
    owner = await person("maya")
    body = {"name": "Maya Tea House", "category": "Food"}
    assert (await owner.post("/v1/merchant", body)).status_code == 201
    await db.execute("UPDATE pay.merchants SET status = 'approved'")
    return owner


@pytest.fixture
def ask(shop):
    async def make(amount: int = 250_00, **extra) -> str:
        body = {"amount": amount, "description": "Two teas", **extra}
        reply = await shop.post("/v1/merchant/payments", body)
        assert reply.status_code == 201, reply.text
        return reply.json()["reference"]

    return make


@pytest.fixture
async def books_agree(api, db):
    """Checks the ledger itself, not the application's opinion of it."""
    yield
    findings, checked = await api.app.state.services.queries.ledger_findings()
    assert findings == []
    assert checked["sum_of_all_balances"] == 0
