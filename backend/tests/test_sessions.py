import asyncio
import base64
import hashlib
import json
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from kavach_pay.infrastructure.security.tokens import generate_private_key

from .conftest import bearer, login, register


async def refresh(api, token):
    return await api.post("/v1/auth/refresh", json={"refresh_token": token})


async def test_refresh_gives_new_tokens_for_the_same_session(api, signed_in, db):
    renewed = await refresh(api, signed_in["refresh_token"])
    assert renewed.status_code == 200
    assert renewed.json()["refresh_token"] != signed_in["refresh_token"]
    assert (await api.get("/v1/auth/validate", headers=bearer(renewed.json()))).status_code == 200
    assert await db.fetchval("SELECT count(*) FROM auth.sessions") == 1


async def test_only_a_hash_of_the_refresh_token_is_stored(signed_in, db):
    stored = await db.fetchval("SELECT token_hash FROM auth.refresh_tokens")
    assert stored == hashlib.sha256(signed_in["refresh_token"].encode()).digest()


async def test_reusing_a_refresh_token_ends_the_session_for_everyone(api, signed_in, db):
    newest = (await refresh(api, signed_in["refresh_token"])).json()
    assert (await refresh(api, signed_in["refresh_token"])).status_code == 401
    # The newest token is now useless too, whoever holds it.
    assert (await refresh(api, newest["refresh_token"])).status_code == 401
    assert (await api.get("/v1/auth/validate", headers=bearer(newest))).status_code == 401
    assert await db.fetchval("SELECT revoke_reason FROM auth.sessions") == "token_reuse"


async def test_reuse_ends_only_that_session(api, signed_in):
    other = (await login(api)).json()
    await refresh(api, signed_in["refresh_token"])
    await refresh(api, signed_in["refresh_token"])
    assert (await api.get("/v1/auth/validate", headers=bearer(other))).status_code == 200


async def test_simultaneous_refreshes_never_both_succeed(api, signed_in, db):
    replies = await asyncio.gather(*(refresh(api, signed_in["refresh_token"]) for _ in range(5)))
    assert sorted(r.status_code for r in replies) == [200, 401, 401, 401, 401]
    assert await db.fetchval("SELECT revoke_reason FROM auth.sessions") == "token_reuse"


async def test_logout_takes_effect_at_once(api, signed_in):
    other = (await login(api)).json()
    assert (await api.post("/v1/auth/logout", headers=bearer(signed_in))).status_code == 204
    assert (await api.get("/v1/auth/validate", headers=bearer(signed_in))).status_code == 401
    assert (await refresh(api, signed_in["refresh_token"])).status_code == 401
    assert (await api.get("/v1/auth/validate", headers=bearer(other))).status_code == 200


async def test_logout_everywhere_ends_only_this_persons_sessions(api, signed_in):
    second = (await login(api)).json()
    await register(api, email="bikash@example.com")
    bikash = (await login(api, email="bikash@example.com")).json()
    path = "/v1/auth/logout-everywhere"
    assert (await api.post(path, headers=bearer(signed_in))).status_code == 204
    assert (await api.get("/v1/auth/validate", headers=bearer(second))).status_code == 401
    assert (await api.get("/v1/auth/validate", headers=bearer(bikash))).status_code == 200
    # An ended session cannot end others.
    await login(api)
    assert (await api.post(path, headers=bearer(signed_in))).status_code == 401


async def test_expired_session_is_refused(api, signed_in, db):
    await db.execute("UPDATE auth.sessions SET expires_at = now() - interval '1 second'")
    assert (await api.get("/v1/auth/validate", headers=bearer(signed_in))).status_code == 401
    assert (await refresh(api, signed_in["refresh_token"])).status_code == 401


async def test_refreshing_does_not_extend_the_session(api, signed_in, db):
    before = await db.fetchval("SELECT expires_at FROM auth.sessions")
    await refresh(api, signed_in["refresh_token"])
    assert await db.fetchval("SELECT expires_at FROM auth.sessions") == before


async def test_another_service_can_verify_with_the_public_key_only(api, signed_in):
    key = (await api.get("/.well-known/jwks.json")).json()["keys"][0]
    assert set(key) == {"kty", "crv", "use", "alg", "kid", "x"}  # no private part
    public = Ed25519PublicKey.from_public_bytes(base64.urlsafe_b64decode(key["x"] + "="))
    options = {"algorithms": ["EdDSA"], "audience": "kavach", "issuer": "kavach-pay"}
    claims = jwt.decode(signed_in["access_token"], public, **options)
    assert claims["exp"] - claims["iat"] == 600
    assert jwt.get_unverified_header(signed_in["access_token"])["kid"] == key["kid"]
    assert "asha" not in json.dumps(claims).lower()


def forged(good: dict, key: str, **changes) -> str:
    return jwt.encode({**good, **changes}, key, algorithm="EdDSA")


@pytest.mark.parametrize(
    "case",
    ["none", "other_key", "expired", "audience", "issuer", "subject", "hs256", "tampered", "junk"],
)
async def test_forged_tokens_are_refused(api, signed_in, private_key, case):
    good = jwt.decode(signed_in["access_token"], options={"verify_signature": False})
    public = (await api.get("/.well-known/jwks.json")).json()["keys"][0]["x"]
    head, body, signature = signed_in["access_token"].split(".")
    token = {
        "none": lambda: jwt.encode(good, None, algorithm="none"),
        "other_key": lambda: forged(good, generate_private_key().decode()),
        "expired": lambda: forged(good, private_key, exp=int(time.time()) - 1),
        "audience": lambda: forged(good, private_key, aud="someone-else"),
        "issuer": lambda: forged(good, private_key, iss="someone-else"),
        "subject": lambda: forged(good, private_key, sub="1 OR 1=1"),
        "hs256": lambda: jwt.encode(good, public, algorithm="HS256"),
        "tampered": lambda: ".".join([head, body[:-4] + "AAAA", signature]),
        "junk": lambda: "junk",
    }[case]()
    # The helper itself makes a token that works, so each refusal is caused by the change.
    control = {"access_token": forged(good, private_key)}
    assert (await api.get("/v1/auth/validate", headers=bearer(control))).status_code == 200
    reply = await api.get("/v1/auth/validate", headers=bearer({"access_token": token}))
    assert reply.status_code == 401
    assert reply.json()["error"]["code"] == "invalid_token"
    assert reply.headers["www-authenticate"] == "Bearer"


async def test_missing_token_is_refused(api):
    for method, path in [("GET", "validate"), ("POST", "logout"), ("POST", "logout-everywhere")]:
        assert (await api.request(method, f"/v1/auth/{path}")).status_code == 401
