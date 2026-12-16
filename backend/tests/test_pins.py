"""MPIN, trusted browsers, recovery, receiving numbers and QR codes."""

import asyncio
import uuid

import pytest

from kavach_pay.domain.codes import read_code
from kavach_pay.domain.errors import Refused
from kavach_pay.domain.pins import check_new_pin

from .conftest import PASSWORD, PIN, bearer, login, register

pytestmark = pytest.mark.usefixtures("books_agree")
EVERYTHING = """SELECT string_agg(x.t::text, ' ') FROM (
    SELECT to_jsonb(p) AS t FROM auth.pins p UNION ALL SELECT to_jsonb(c) FROM auth.recovery_codes c
    UNION ALL SELECT to_jsonb(d) FROM auth.trusted_devices d
    UNION ALL SELECT to_jsonb(l) FROM pay.audit_log l
    UNION ALL SELECT to_jsonb(k) FROM pay.idempotency_keys k) x"""


def code_of(reply) -> str:
    return reply.json()["error"]["code"]


async def send(who, to, pin=PIN, amount=10_00, key=None):
    body = {"to": to.email, "amount": amount, "pin": pin}
    return await who.post("/v1/transfers", body, key)


@pytest.mark.parametrize("pin", ["1111", "1234", "4321", "9012", "1212", "123", "12a4", "١٢٣٥"])
def test_weak_pins_are_refused(pin):
    with pytest.raises(Refused):
        check_new_pin(pin)


@pytest.mark.parametrize("pin", ["2580", "7193", "1135"])
def test_other_pins_are_fine(pin):
    check_new_pin(pin)


async def test_a_wrong_pin_moves_nothing_and_the_fifth_locks(person):
    asha, bikash = await person("asha", 100_00), await person("bikash")
    replies = [await send(asha, bikash, "7193") for _ in range(5)]
    assert [code_of(r) for r in replies] == ["wrong_pin"] * 4 + ["pin_locked"]
    assert "1 try left" in replies[3].json()["error"]["message"]
    right = await send(asha, bikash)  # the pause counts for the right PIN as well
    assert (right.status_code, code_of(right)) == (429, "pin_locked")
    assert int(right.headers["retry-after"]) > 800
    assert await asha.balance() == 100_00


async def test_ten_wrong_tries_block_until_the_password_is_given(person, db):
    asha, bikash = await person("asha", 100_00), await person("bikash")
    last = None
    for _ in range(10):
        await db.execute("UPDATE auth.pins SET locked_until = NULL")
        last = await send(asha, bikash, "7193")
    assert code_of(last) == "pin_blocked"
    await db.execute("UPDATE auth.pins SET locked_until = NULL")
    assert code_of(await send(asha, bikash)) == "pin_blocked"
    body = {"password": PASSWORD, "pin": "7193"}
    assert (await asha.send("PUT", "/v1/auth/pin", body)).status_code == 204
    assert (await send(asha, bikash, "7193")).status_code == 201


async def test_guesses_sent_together_are_all_counted(person, db):
    asha, bikash = await person("asha", 100_00), await person("bikash")
    replies = await asyncio.gather(*(send(asha, bikash, "7193") for _ in range(30)))
    assert all(r.status_code != 201 for r in replies)
    assert sum(code_of(r) == "wrong_pin" for r in replies) <= 4
    assert await db.fetchval("SELECT failures FROM auth.pins ORDER BY failures DESC LIMIT 1") <= 10


async def test_a_right_pin_forgives_earlier_mistakes(person, db):
    asha, bikash = await person("asha", 100_00), await person("bikash")
    for _ in range(3):
        for _ in range(4):
            await send(asha, bikash, "7193")
        assert (await send(asha, bikash)).status_code == 201


async def test_without_a_pin_nothing_can_be_sent(api, person):
    bikash = await person("bikash")
    await register(api, email="chandra@example.com")
    chandra = type(bikash)(
        api, "chandra@example.com", (await login(api, "chandra@example.com")).json()
    )
    await chandra.post("/v1/wallet/top-ups", {"amount": 100_00})
    assert code_of(await send(chandra, bikash)) == "no_pin"
    assert (await chandra.get("/v1/auth/security")).json()["pin"] is False


async def test_the_pin_approves_one_request_only(person):
    """The same key with another amount or recipient is refused, also with the right PIN."""
    asha, bikash = await person("asha", 100_00), await person("bikash")
    chandra, key = await person("chandra"), uuid.uuid4().hex
    assert (await send(asha, bikash, key=key)).status_code == 201
    assert (await send(asha, bikash, key=key)).status_code == 201  # the same reply, sent again
    assert (await send(asha, bikash, amount=20_00, key=key)).status_code == 409
    assert (await send(asha, chandra, key=key)).status_code == 409
    assert await asha.balance() == 90_00


async def test_a_payment_needs_the_amount_that_was_shown(person, ask):
    asha, reference = await person("asha", 500_00), await ask(250_00)
    assert code_of(await asha.pay(reference, 25_00)) == "amount_differs"
    assert code_of(await asha.pay(reference, pin="7193")) == "wrong_pin"
    assert await asha.balance() == 500_00


async def test_setting_a_pin_needs_the_password(person):
    asha = await person("asha")
    wrong = await asha.send("PUT", "/v1/auth/pin", {"password": "not mine", "pin": "7193"})
    assert (wrong.status_code, code_of(wrong)) == (422, "wrong_password")


async def test_a_trusted_browser_signs_in_with_the_pin(api, person):
    asha = await person("asha")
    device = (await asha.post("/v1/auth/devices", {"password": PASSWORD})).json()["device_token"]
    assert (await asha.post("/v1/auth/devices")).status_code == 422
    path, right = "/v1/auth/login-pin", {"device_token": device, "pin": PIN}
    reply = await api.post(path, json=right)
    assert reply.status_code == 200
    assert (await api.get("/v1/wallet", headers=bearer(reply.json()))).status_code == 200
    assert code_of(await api.post(path, json={**right, "pin": "7193"})) == "wrong_pin"
    unknown = await api.post(path, json={**right, "device_token": "x" * 43})
    assert (unknown.status_code, code_of(unknown)) == (401, "unknown_device")
    # A new PIN ends the trust.
    await asha.send("PUT", "/v1/auth/pin", {"password": PASSWORD, "pin": "7193"})
    assert code_of(await api.post(path, json={**right, "pin": "7193"})) == "unknown_device"


async def test_a_frozen_account_cannot_sign_in_with_the_pin(api, person, db):
    asha = await person("asha")
    device = (await asha.post("/v1/auth/devices", {"password": PASSWORD})).json()["device_token"]
    await db.execute("UPDATE auth.accounts SET status = 'frozen'")
    reply = await api.post("/v1/auth/login-pin", json={"device_token": device, "pin": PIN})
    assert reply.status_code == 401


async def test_recovery_code_works_once(api):
    code = (await register(api)).json()["recovery_code"]
    old = (await login(api)).json()
    body = {"email": "asha@example.com", "code": code.lower(), "password": "kmtrwz"}
    wrong = await api.post("/v1/auth/recover", json={**body, "code": "AAAAA-BBBBB"})
    assert code_of(wrong) == "wrong_code"
    assert (await api.post("/v1/auth/recover", json=body)).status_code == 204
    assert (await api.get("/v1/wallet", headers=bearer(old))).status_code == 401
    assert (await login(api, password="kmtrwz")).status_code == 200
    assert code_of(await api.post("/v1/auth/recover", json=body)) == "wrong_code"


async def test_an_unused_session_ends(api, signed_in, db):
    await db.execute("UPDATE auth.sessions SET last_used_at = now() - interval '13 hours'")
    body = {"refresh_token": signed_in["refresh_token"]}
    assert (await api.post("/v1/auth/refresh", json=body)).status_code == 401


async def test_no_secret_is_stored_readable(api, person, db):
    asha, bikash = await person("asha", 100_00), await person("bikash")
    device = (await asha.post("/v1/auth/devices", {"password": PASSWORD})).json()["device_token"]
    code = (await asha.post("/v1/auth/recovery-code", {"password": PASSWORD})).json()
    await send(asha, bikash)
    stored = await db.fetchval(EVERYTHING)
    assert device not in stored and code["recovery_code"] not in stored
    assert '"pin"' not in stored  # no request body was kept


# Receiving


async def test_money_arrives_by_number(person):
    asha, bikash = await person("asha", 100_00), await person("bikash")
    number = (await bikash.get("/v1/wallet")).json()["pay_id"]
    found = (await asha.get("/v1/recipients", params={"to": number.lower()})).json()
    assert found == {"kind": "person", "pay_id": number, "name": "Bikash", "about": ""}
    body = {"to": number, "amount": 30_00, "pin": PIN}
    assert (await asha.post("/v1/transfers", body)).status_code == 201
    incoming = (await bikash.get("/v1/transactions", params={"incoming": True})).json()["items"]
    assert [(i["amount"], i["counterparty"]) for i in incoming] == [(30_00, "Asha")]
    assert (await asha.get("/v1/transactions?incoming=true&kind=transfer")).json()["items"] == []


async def test_paying_a_shop_at_the_counter(person, shop):
    asha = await person("asha", 100_00)
    number = (await shop.get("/v1/merchant")).json()["pay_id"]
    path, body = f"/v1/shops/{number}/payments", {"amount": 45_00, "pin": PIN}
    paid = await asha.post(path, body)
    assert paid.status_code == 201 and paid.json()["to"] == "Maya Tea House"
    listed = (await shop.get("/v1/merchant/payments")).json()["items"]
    assert (listed[0]["state"], listed[0]["amount"], listed[0]["payer"]) == (
        "completed",
        45_00,
        "Asha",
    )
    back = await shop.post(
        f"/v1/merchant/payments/{paid.json()['reference']}/refunds", {"amount": 5_00}
    )
    assert back.status_code == 201 and await asha.balance() == 60_00
    assert (await shop.post(path, body)).status_code == 409  # the owner
    missing = await asha.post("/v1/shops/KM0000000000/payments", body)
    assert missing.status_code == 404
    assert (await asha.post("/v1/shops/nonsense/payments", body)).status_code == 422


async def test_codes(person, shop, ask):
    asha, bikash = await person("asha"), await person("bikash")
    number = (await bikash.get("/v1/wallet")).json()["pay_id"]
    store = (await shop.get("/v1/merchant")).json()["pay_id"]
    reference = await ask(250_00)
    read = lambda text: asha.post("/v1/codes", {"text": text})  # noqa: E731
    person_code = (await read(f"https://any.example/to/{number}?amount=2500")).json()
    assert (person_code["kind"], person_code["name"], person_code["amount"]) == (
        "person",
        "Bikash",
        2500,
    )
    assert (await read(f"http://localhost:3000/to/{store}")).json()["kind"] == "shop"
    payment = (await read(f"http://localhost:3000/pay/{reference}")).json()
    assert (payment["reference"], payment["amount"]) == (reference, 250_00)
    assert code_of(await read("00020101021229300012D156000000000510A93FO3230Q")) == "other_network"
    assert code_of(await read("https://example.com/")) == "not_our_code"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "http://[",
        "javascript:alert(1)",
        "ftp://x/to/KP0123456789",
        "http://x/to/KP0123456789/more",
        "http://x/to/KP0123456789?amount=-5",
        "http://x/to/KP0123456789?amount=0",
        "http://x/to/KP0123456789?amount=1e9",
        "http://x/pay/pay_short",
    ],
)
def test_strange_codes_are_refused(text):
    with pytest.raises(Refused):
        read_code(text)
