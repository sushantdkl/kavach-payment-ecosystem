"""Every test here ends with a check that the books still agree."""

import asyncio
import uuid

import asyncpg
import pytest

pytestmark = pytest.mark.usefixtures("books_agree")


def codes(replies) -> list[int]:
    return sorted(r.status_code for r in replies)


async def test_top_up_transfer_and_history(person):
    asha, bikash = await person("asha", 1000_00), await person("bikash")
    body = {"email": bikash.email, "amount": 250_50, "note": "Lunch"}
    reply = (await asha.post("/v1/transfers", body)).json()
    assert reply["balance"] == 749_50 and reply["to"] == "Bikash"
    assert await bikash.balance() == 250_50
    items = (await asha.get("/v1/transactions")).json()["items"]
    assert [(i["kind"], i["amount"], i["counterparty"]) for i in items] == [
        ("transfer", -250_50, "Bikash"),
        ("top_up", 1000_00, "Sandbox funding"),
    ]
    one = await bikash.get(f"/v1/transactions/{reply['transaction_id']}")
    assert one.json()["amount"] == 250_50 and one.json()["counterparty"] == "Asha"


async def test_a_stranger_cannot_see_a_transaction(person):
    asha, other = await person("asha", 100), await person("other")
    found = (await asha.get("/v1/transactions")).json()["items"][0]["id"]
    assert (await other.get(f"/v1/transactions/{found}")).status_code == 404


async def test_history_pages_have_no_gaps_or_repeats(person):
    asha = await person("asha")
    for amount in range(1, 8):
        await asha.post("/v1/wallet/top-ups", {"amount": amount})
    seen, before = [], None
    while True:
        params = {"limit": 3, **({"before": before} if before else {})}
        page = (await asha.get("/v1/transactions", params=params)).json()
        seen += [i["amount"] for i in page["items"]]
        before = page["next"]
        if not before:
            break
    assert seen == [7, 6, 5, 4, 3, 2, 1]


async def test_simultaneous_transfers_cannot_overspend(person):
    asha, bikash = await person("asha", 100_00), await person("bikash")
    body = {"email": bikash.email, "amount": 30_00}
    replies = await asyncio.gather(*(asha.post("/v1/transfers", body) for _ in range(10)))
    assert codes(replies) == [201] * 3 + [409] * 7
    assert (await asha.balance(), await bikash.balance()) == (10_00, 90_00)


async def test_opposite_transfers_do_not_deadlock(person):
    asha, bikash = await person("asha", 500_00), await person("bikash", 500_00)
    jobs = []
    for _ in range(10):
        jobs.append(asha.post("/v1/transfers", {"email": bikash.email, "amount": 1_00}))
        jobs.append(bikash.post("/v1/transfers", {"email": asha.email, "amount": 1_00}))
    assert codes(await asyncio.gather(*jobs)) == [201] * 20
    assert await asha.balance() == await bikash.balance() == 500_00


async def test_the_same_key_pays_once_even_when_sent_together(person):
    asha, bikash = await person("asha", 100_00), await person("bikash")
    body, key = {"email": bikash.email, "amount": 40_00}, uuid.uuid4().hex
    replies = await asyncio.gather(*(asha.post("/v1/transfers", body, key) for _ in range(6)))
    assert codes(replies) == [201] * 6
    assert len({r.json()["transaction_id"] for r in replies}) == 1
    assert await bikash.balance() == 40_00


async def test_a_key_cannot_be_reused_for_something_else(person):
    asha, key = await person("asha"), uuid.uuid4().hex
    await asha.post("/v1/wallet/top-ups", {"amount": 5}, key)
    again = await asha.post("/v1/wallet/top-ups", {"amount": 6}, key)
    assert again.status_code == 409 and again.json()["error"]["code"] == "idempotency_key_reused"


async def test_a_refused_request_can_be_retried_with_the_same_key(person):
    asha, bikash = await person("asha"), await person("bikash")
    body, key = {"email": bikash.email, "amount": 10}, uuid.uuid4().hex
    assert (await asha.post("/v1/transfers", body, key)).status_code == 409
    await asha.post("/v1/wallet/top-ups", {"amount": 10})
    assert (await asha.post("/v1/transfers", body, key)).status_code == 201


async def test_keys_of_different_people_do_not_mix(person):
    asha, bikash = await person("asha"), await person("bikash")
    key = uuid.uuid4().hex
    for who in (asha, bikash):
        assert (await who.post("/v1/wallet/top-ups", {"amount": 5}, key)).status_code == 201
    assert await bikash.balance() == 5


async def test_daily_top_up_limit_holds_when_requests_arrive_together(person):
    asha = await person("asha")
    body = {"amount": 60_000_00}
    replies = await asyncio.gather(*(asha.post("/v1/wallet/top-ups", body) for _ in range(4)))
    assert codes(replies) == [201, 422, 422, 422]
    assert (await asha.get("/v1/wallet")).json()["top_up_left_today"] == 40_000_00


@pytest.mark.parametrize("amount", [0, -5, 1.5, "100", True, None, 10**30])
async def test_bad_amounts_are_refused(person, amount):
    asha, bikash = await person("asha", 100), await person("bikash")
    body = {"email": bikash.email, "amount": amount}
    assert (await asha.post("/v1/transfers", body)).status_code == 422
    assert await asha.balance() == 100


async def test_money_moves_need_a_key_and_a_session(api, person):
    asha = await person("asha")
    bare = await api.post("/v1/wallet/top-ups", json={"amount": 5}, headers=asha.headers)
    assert bare.status_code == 422 and bare.json()["error"]["code"] == "idempotency_key"
    anyone = await api.post("/v1/wallet/top-ups", json={"amount": 5})
    assert anyone.status_code == 401


async def test_recipients(person):
    asha, bikash = await person("asha"), await person("bikash")
    found = await asha.get("/v1/recipients", params={"email": bikash.email})
    assert found.json() == {"email": bikash.email, "full_name": "Bikash"}
    for email in (asha.email, "nobody@example.com"):
        assert (await asha.get("/v1/recipients", params={"email": email})).status_code == 422


# Payments


async def test_payment_from_request_to_receipt(person, shop, ask):
    asha, reference = await person("asha", 1000_00), await ask(250_00)
    seen = (await asha.get(f"/v1/payments/{reference}")).json()
    assert (seen["merchant"], seen["amount"]) == ("Maya Tea House", 250_00)
    assert seen["state"] == "created"
    paid = await asha.post(f"/v1/payments/{reference}/pay")
    assert paid.status_code == 201 and paid.json()["balance"] == 750_00
    profile = (await shop.get("/v1/merchant")).json()
    assert (profile["balance"], profile["payments_today"]) == (250_00, 1)
    detail = (await shop.get(f"/v1/merchant/payments/{reference}")).json()
    assert detail["state"] == "completed" and detail["payer"] == "Asha"
    item = (await asha.get("/v1/transactions")).json()["items"][0]
    assert item["payment_reference"] == reference and item["counterparty"] == "Maya Tea House"


async def test_two_people_cannot_both_pay(person, ask):
    asha, bikash = await person("asha", 500_00), await person("bikash", 500_00)
    path = f"/v1/payments/{await ask(100_00)}/pay"
    replies = await asyncio.gather(*(p.post(path) for p in (asha, bikash) * 4))
    assert codes(replies) == [201] + [409] * 7
    assert sorted([await asha.balance(), await bikash.balance()]) == [400_00, 500_00]


async def test_expired_and_cancelled_payments_cannot_be_paid(person, shop, ask, db):
    asha = await person("asha", 500_00)
    old, cancelled = await ask(), await ask()
    await db.execute("UPDATE pay.payments SET expires_at = now() WHERE reference = $1", old)
    assert (await shop.post(f"/v1/merchant/payments/{cancelled}/cancel")).status_code == 204
    for reference, code in ((old, "payment_expired"), (cancelled, "payment_cancelled")):
        reply = await asha.post(f"/v1/payments/{reference}/pay")
        assert reply.status_code == 409 and reply.json()["error"]["code"] == code
    listed = await shop.get("/v1/merchant/payments", params={"state": "expired"})
    assert [p["reference"] for p in listed.json()["items"]] == [old]


async def test_paying_and_cancelling_together_has_one_winner(person, shop, ask):
    asha = await person("asha", 500_00)
    for _ in range(5):
        reference = await ask(1_00)
        paid, cancelled = await asyncio.gather(
            asha.post(f"/v1/payments/{reference}/pay"),
            shop.post(f"/v1/merchant/payments/{reference}/cancel"),
        )
        assert (paid.status_code, cancelled.status_code) in {(201, 409), (409, 204)}


async def test_owner_cannot_pay_own_shop(shop, ask):
    await shop.post("/v1/wallet/top-ups", {"amount": 500_00})
    reply = await shop.post(f"/v1/payments/{await ask()}/pay")
    assert reply.status_code == 409 and reply.json()["error"]["code"] == "own_shop"


async def test_refunds_together_never_exceed_the_payment(person, shop, ask):
    asha, reference = await person("asha", 100_00), await ask(100_00)
    await asha.post(f"/v1/payments/{reference}/pay")
    path = f"/v1/merchant/payments/{reference}/refunds"
    replies = await asyncio.gather(*(shop.post(path, {"amount": 40_00}) for _ in range(5)))
    assert codes(replies) == [201, 201, 422, 422, 422]
    assert await asha.balance() == 80_00
    detail = (await shop.get(f"/v1/merchant/payments/{reference}")).json()
    assert detail["refunded"] == 80_00 and len(detail["refunds"]) == 2


async def test_another_shop_cannot_touch_a_payment(person, ask, db):
    reference, rival = await ask(), await person("rival")
    await rival.post("/v1/merchant", {"name": "Rival", "category": "Food"})
    await db.execute("UPDATE pay.merchants SET status = 'approved'")
    base = f"/v1/merchant/payments/{reference}"
    assert (await rival.get(base)).status_code == 404
    assert (await rival.post(f"{base}/cancel")).status_code == 404
    assert (await rival.post(f"{base}/refunds", {"amount": 1})).status_code == 404


async def test_shop_must_be_approved(person, shop, ask, db):
    asha, reference = await person("asha", 500_00), await ask()
    await db.execute("UPDATE pay.merchants SET status = 'suspended'")
    body = {"amount": 5, "description": "Tea"}
    assert (await shop.post("/v1/merchant/payments", body)).status_code == 403
    assert (await asha.post(f"/v1/payments/{reference}/pay")).status_code == 403
    assert await asha.balance() == 500_00


# The database refuses what the application should never ask for


async def test_database_refuses_money_from_nowhere(person, owner_url, database_url):
    await person("asha", 100)
    conn = await asyncpg.connect(database_url)  # with the application's own rights
    try:
        with pytest.raises(asyncpg.CheckViolationError, match="adding up to"):
            async with conn.transaction():
                found = await conn.fetchval(
                    """INSERT INTO pay.transactions (kind, reference_id)
                       VALUES ('top_up', gen_random_uuid()) RETURNING id"""
                )
                await conn.execute(
                    """INSERT INTO pay.entries (transaction_id, account_id, amount, balance_after)
                       SELECT $1, id, 500, balance + 500 FROM pay.ledger_accounts
                       WHERE kind = 'wallet'""",
                    found,
                )
        with pytest.raises(asyncpg.CheckViolationError, match="has 0 entries"):
            await conn.execute(
                """INSERT INTO pay.transactions (kind, reference_id)
                   VALUES ('top_up', gen_random_uuid())"""
            )
        for forbidden in (
            "UPDATE pay.ledger_accounts SET balance = 10",
            "UPDATE pay.entries SET amount = 1",
            "DELETE FROM pay.entries",
            "DELETE FROM pay.audit_log",
            "DELETE FROM auth.accounts",
            "INSERT INTO pay.ledger_accounts (kind, balance) VALUES ('funding', 5)",
        ):
            with pytest.raises(asyncpg.InsufficientPrivilegeError):
                await conn.execute(forbidden)
    finally:
        await conn.close()
    owner = await asyncpg.connect(owner_url)
    try:
        with pytest.raises(asyncpg.RaiseError, match="append-only"):
            await owner.execute("DELETE FROM pay.entries")  # not even the owner, by accident
    finally:
        await owner.close()


async def test_database_refuses_to_reopen_a_payment(person, ask, db):
    asha, reference = await person("asha", 500_00), await ask()
    await asha.post(f"/v1/payments/{reference}/pay")
    with pytest.raises(asyncpg.CheckViolationError, match="cannot go from completed"):
        await db.execute(
            "UPDATE pay.payments SET state = 'created', payer_id = NULL, completed_at = NULL"
        )
