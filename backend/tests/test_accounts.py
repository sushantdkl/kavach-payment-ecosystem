import asyncio

import pytest
from argon2 import extract_parameters

from .conftest import PASSWORD, bearer, login, register


async def test_register_then_login_then_validate(api):
    created = await register(api, email="Asha.Gurung@Example.com")
    assert created.status_code == 201
    assert created.json()["email"] == "asha.gurung@example.com"
    assert "password" not in created.text

    tokens = (await login(api, email="ASHA.gurung@example.com")).json()
    assert tokens["expires_in"] == 600

    who = await api.get("/v1/auth/validate", headers=bearer(tokens))
    assert who.status_code == 200
    assert who.json()["account_id"] == created.json()["account_id"]


async def test_password_is_stored_only_as_argon2id_at_the_owasp_setting(api, db):
    await register(api)
    stored = await db.fetchval("SELECT password_hash FROM auth.accounts")
    settings = extract_parameters(stored)
    assert stored.startswith("$argon2id$") and PASSWORD not in stored
    assert (settings.memory_cost, settings.time_cost, settings.parallelism) == (19456, 2, 1)


@pytest.mark.parametrize(
    "password",
    ["k7m2x", "123456", "Password", "PasswordPassword", "a" * 20, "x" * 129],
)
async def test_weak_passwords_are_refused_without_being_repeated(api, db, password):
    reply = await register(api, password=password)
    assert reply.status_code == 422
    assert reply.json()["error"]["field"] == "password"
    assert password not in reply.text
    assert await db.fetchval("SELECT count(*) FROM auth.accounts") == 0


@pytest.mark.parametrize("password", ["kmtrwz", "482915", "k7m2x9"])
async def test_six_letters_or_numbers_are_enough(api, password):
    assert (await register(api, password=password)).status_code == 201


async def test_email_address_cannot_be_the_password(api):
    reply = await register(api, email="longaddress@example.com", password="LongAddress@example.com")
    assert reply.status_code == 422


async def test_a_phrase_needs_no_digits_or_symbols(api):
    assert (await register(api, password="correct horse battery")).status_code == 201


async def test_password_typed_with_composed_or_separate_accents_is_the_same(api):
    await register(api, password="cafe\u0301 by the old bridge")
    assert (await login(api, password="caf\u00e9 by the old bridge")).status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        {"email": "not-an-email"},
        {"email": "a\u0000b@example.com"},
        {"full_name": "   "},
        {"full_name": "Asha\u0000"},
        {"full_name": "x" * 101},
        {"role": "admin"},
    ],
)
async def test_bad_registrations_are_refused(api, db, body):
    assert (await register(api, **body)).status_code == 422
    assert await db.fetchval("SELECT count(*) FROM auth.accounts") == 0


async def test_invalid_input_never_comes_back_in_the_reply(api):
    secret = "my secret phrase here"
    reply = await api.post("/v1/auth/login", json={"email": "bad", "password": secret})
    assert reply.status_code == 422 and secret not in reply.text
    reply = await api.post("/v1/auth/login", content=b'{"password": "my secret phrase here"')
    assert reply.status_code == 422 and secret not in reply.text
    lone_surrogate = b'{"email": "a@example.com", "password": "\\ud800 long enough phrase"}'
    reply = await api.post("/v1/auth/login", content=lone_surrogate)
    assert reply.status_code == 422


async def test_simultaneous_registrations_create_one_account(api, db):
    replies = await asyncio.gather(*(register(api) for _ in range(6)))
    assert sorted(r.status_code for r in replies) == [201, 409, 409, 409, 409, 409]
    assert await db.fetchval("SELECT count(*) FROM auth.accounts") == 1


async def test_unknown_email_and_wrong_password_look_the_same(api):
    await register(api)
    hasher = api.app.state.services.auth.hasher
    runs = []
    original = hasher._verify

    def counted(stored, password):
        runs.append(extract_parameters(stored))
        return original(stored, password)

    hasher._verify = counted
    wrong = await login(api, password="not the right phrase")
    unknown = await login(api, email="nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"] == unknown.json()["error"]
    # Both paths ran one hash with equal cost.
    assert len(runs) == 2 and runs[0] == runs[1]


async def test_the_decoy_password_signs_nobody_in(api):
    reply = await login(api, email="nobody@example.com", password="no account has this password")
    assert reply.status_code == 401


async def test_frozen_account_is_told_only_after_the_right_password(api, db):
    await register(api)
    tokens = (await login(api)).json()
    await db.execute("UPDATE auth.accounts SET status = 'frozen'")
    assert (await login(api, password="not the right phrase")).status_code == 401
    assert (await login(api)).status_code == 403
    assert (await api.get("/v1/auth/validate", headers=bearer(tokens))).status_code == 401
    body = {"refresh_token": tokens["refresh_token"]}
    assert (await api.post("/v1/auth/refresh", json=body)).status_code == 401


async def test_old_hashes_are_upgraded_at_login(start, db):
    weak = await start(argon2_memory_kib=8192)
    await register(weak)
    before = await db.fetchval("SELECT password_hash FROM auth.accounts")
    current = await start()
    assert (await login(current)).status_code == 200
    after = await db.fetchval("SELECT password_hash FROM auth.accounts")
    assert extract_parameters(before).memory_cost == 8192
    assert extract_parameters(after).memory_cost == 19456
    assert (await login(current)).status_code == 200
