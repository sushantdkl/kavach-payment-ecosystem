import asyncio

from kavach_pay.application.use_cases.administration import Administration
from kavach_pay.domain.errors import forbidden
from kavach_pay.infrastructure.database.maintenance import clean_up
from kavach_pay.infrastructure.database.repositories import Accounts

from .conftest import bearer, login, register

WRONG = "not the right phrase"


async def test_guessing_one_account_is_stopped_before_hashing(start, db):
    api = await start(login_attempts_per_account=3)
    await register(api)
    for _ in range(3):
        assert (await login(api, password=WRONG)).status_code == 401
    runs = []
    api.app.state.services.auth.hasher._verify = lambda *a: runs.append(a)
    refused = await login(api)  # even the right password must wait
    assert refused.status_code == 429 and int(refused.headers["retry-after"]) > 0
    assert runs == []


async def test_limit_is_shared_between_pods(start):
    one, two = await start(login_attempts_per_account=4), await start(login_attempts_per_account=4)
    await register(one)
    replies = await asyncio.gather(*(login(p, password=WRONG) for p in (one, two) * 4))
    assert sorted(r.status_code for r in replies) == [401] * 4 + [429] * 4


async def test_limit_ends_with_its_window(start, db):
    api = await start(login_attempts_per_account=1)
    await register(api)
    await login(api, password=WRONG)
    assert (await login(api)).status_code == 429
    await db.execute("UPDATE auth.rate_limits SET expires_at = now() - interval '1 second'")
    assert (await login(api)).status_code == 200


async def test_correct_logins_are_not_limited(start):
    api = await start(login_attempts_per_account=2, login_attempts_per_address=2)
    await register(api)
    assert [(await login(api)).status_code for _ in range(5)] == [200] * 5


async def test_own_logins_do_not_reset_an_attackers_address(start):
    api = await start(login_attempts_per_address=3)
    await register(api)
    for i in range(3):
        assert (await login(api, email=f"v{i}@example.com", password=WRONG)).status_code == 401
        if i < 2:
            assert (await login(api)).status_code == 200
    assert (await login(api, email="v9@example.com", password=WRONG)).status_code == 429


async def test_registrations_are_limited_by_address(start):
    api = await start(registrations_per_address=2)
    codes = [(await register(api, email=f"p{i}@example.com")).status_code for i in range(3)]
    assert codes == [201, 201, 429]


async def test_forwarded_address_is_ignored_unless_trusted(start):
    api = await start(login_attempts_per_address=1)
    for i, expected in enumerate([401, 429]):
        headers = {"X-Forwarded-For": f"198.51.100.{i}"}
        reply = await login(api, email=f"v{i}@example.com", password=WRONG, headers=headers)
        assert reply.status_code == expected


async def test_trusted_gateway_address_cannot_be_invented(start):
    api = await start(login_attempts_per_address=1, trust_forwarded_for=True)
    codes = []
    for invented, real in [("1.1.1.1", "198.51.100.7"), ("2.2.2.2", "198.51.100.7")]:
        headers = {"X-Forwarded-For": f"{invented}, {real}"}
        codes.append(
            (await login(api, email=f"{invented}@example.com", headers=headers)).status_code
        )
    assert codes == [401, 429]
    other = {"X-Forwarded-For": "198.51.100.8"}
    assert (await login(api, headers=other)).status_code == 401


async def test_limits_table_holds_no_email_or_address(api, db):
    await login(api)
    rows = await db.fetch("SELECT bucket FROM auth.rate_limits")
    assert len(rows) == 2 and all(len(r["bucket"]) == 32 for r in rows)


async def test_too_many_at_once_are_refused_quickly(start):
    api = await start(max_in_flight=2)
    await register(api)
    replies = await asyncio.gather(*(login(api) for _ in range(6)))
    codes = [r.status_code for r in replies]
    assert codes.count(503) == 4 and codes.count(200) == 2
    assert (await login(api)).status_code == 200  # places are given back


async def test_slow_request_is_cut_off(start, monkeypatch):
    api = await start(request_timeout_seconds=0.2)

    async def stuck(self, email):
        await asyncio.sleep(5)

    monkeypatch.setattr(Accounts, "by_email", stuck)
    reply = await login(api)
    assert reply.status_code == 503 and reply.json()["error"]["code"] == "timeout"


async def test_only_the_whole_ledger_may_take_longer(start, monkeypatch):
    # Registering and signing in hash with Argon2id, which took longer than a 0.2 s limit on a busy
    # laptop and cut them off before the ledger was reached. So the limit is well above one hash,
    # and the ledger check takes longer than the limit.
    api = await start(request_timeout_seconds=2.0)

    async def slow(self, *_):
        await asyncio.sleep(2.5)
        raise forbidden("not_allowed", "You may not do this.")

    monkeypatch.setattr(Administration, "reconcile", slow)
    await register(api)
    tokens = (await login(api)).json()
    reply = await api.post("/v1/admin/reconciliations", headers=bearer(tokens))
    assert reply.status_code == 403


async def test_large_bodies_are_refused(api):
    async def chunks():
        for _ in range(40):
            yield b"x" * 1024

    reply = await api.post("/v1/auth/login", content=chunks())
    assert reply.status_code == 413


async def test_clean_up_removes_only_what_is_finished(api, signed_in, db):
    await login(api)
    await login(api, password=WRONG)
    await db.execute("UPDATE auth.rate_limits SET expires_at = now() - interval '1 second'")
    await db.execute(
        """UPDATE auth.sessions SET expires_at = now() - interval '31 days'
           WHERE id = (SELECT id FROM auth.sessions LIMIT 1)"""
    )
    removed = await clean_up(api.app.state.database)
    assert removed == {
        "rate_limits": 3,
        "sessions": 1,
        "trusted_devices": 0,
        "idempotency_keys": 0,
    }
    assert await db.fetchval("SELECT count(*) FROM auth.refresh_tokens") == 1
