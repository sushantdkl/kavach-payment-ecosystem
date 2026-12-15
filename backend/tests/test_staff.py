"""Merchants, staff permissions, audit, reconciliation and webhooks."""

import asyncio
import hashlib
import hmac
import json

import httpx
import pytest

from kavach_pay.bootstrap.container import make_secrets
from kavach_pay.infrastructure.messaging.webhooks import Dispatcher, Targets

from .conftest import PASSWORD, login

READS = "overview report customers merchants payments audit reconciliations".split()


async def test_customers_see_nothing_of_administration(person):
    asha = await person("asha")
    for path in READS:
        assert (await asha.get(f"/v1/admin/{path}")).status_code == 403
    assert (await asha.post("/v1/admin/reconciliations")).status_code == 403


async def test_staff_pages_answer(person):
    viewer = await person("viewer", role="viewer")
    for path in READS:
        assert (await viewer.get(f"/v1/admin/{path}")).status_code == 200, path


@pytest.mark.parametrize(
    ("role", "freeze", "role_change", "ledger"),
    [
        ("viewer", 403, 403, 403),
        ("operator", 204, 403, 403),
        ("finance", 403, 403, 201),
        ("administrator", 204, 204, 201),
    ],
)
async def test_each_role_can_do_only_its_work(person, db, role, freeze, role_change, ledger):
    staff, asha = await person("staff", role=role), await person("asha")
    found = await db.fetchval("SELECT id FROM auth.accounts WHERE email = $1", asha.email)
    base = f"/v1/admin/customers/{found}"
    assert (await staff.send("PUT", f"{base}/status", {"frozen": True})).status_code == freeze
    assert (await staff.send("PUT", f"{base}/role", {"role": "viewer"})).status_code == role_change
    assert (await staff.post("/v1/admin/reconciliations")).status_code == ledger


async def test_operator_cannot_freeze_staff_or_self(person, db):
    operator = await person("op", role="operator")
    await person("boss", role="administrator")
    ids = {r["email"]: r["id"] for r in await db.fetch("SELECT id, email FROM auth.accounts")}
    for email, code in (("boss@example.com", 403), (operator.email, 409)):
        path = f"/v1/admin/customers/{ids[email]}/status"
        assert (await operator.send("PUT", path, {"frozen": True})).status_code == code


async def test_freezing_works_at_once_and_is_recorded(api, person, db):
    operator, asha = await person("op", role="operator"), await person("asha", 500)
    await operator.post("/v1/wallet/top-ups", {"amount": 100})
    found = await db.fetchval("SELECT id FROM auth.accounts WHERE email = $1", asha.email)
    path = f"/v1/admin/customers/{found}/status"
    await operator.send("PUT", path, {"frozen": True})
    assert (await asha.get("/v1/wallet")).status_code == 401
    assert (await login(api, email=asha.email)).status_code == 403
    sent = await operator.post("/v1/transfers", {"email": asha.email, "amount": 5})
    assert sent.status_code == 404  # a frozen person cannot receive
    await operator.send("PUT", path, {"frozen": False})
    assert (await login(api, email=asha.email)).status_code == 200
    log = (await operator.get("/v1/admin/audit")).json()["items"]
    assert [e["action"] for e in log] == ["account_unfrozen", "account_frozen"]
    assert log[0]["actor"] == "Op"


async def test_merchant_is_approved_by_someone_else(person):
    operator, asha = await person("op", role="operator"), await person("asha")
    for who in (operator, asha):
        await who.post("/v1/merchant", {"name": f"Shop of {who.email}", "category": "Food"})
    listed = (await operator.get("/v1/admin/merchants", params={"status": "pending"})).json()
    assert len(listed["items"]) == 2
    for shop in listed["items"]:
        path = f"/v1/admin/merchants/{shop['id']}/status"
        code = (await operator.send("PUT", path, {"status": "approved"})).status_code
        assert code == (409 if shop["owner"] == operator.email else 204)
    assert (await asha.get("/v1/merchant")).json()["status"] == "approved"


async def test_one_shop_per_person(person):
    asha = await person("asha")
    body = {"name": "Shop", "category": "Food"}
    replies = await asyncio.gather(*(asha.post("/v1/merchant", body) for _ in range(3)))
    assert sorted(r.status_code for r in replies) == [201, 409, 409]


async def test_reconciliation_agrees_and_then_finds_tampering(person, shop, ask, db):
    finance, asha = await person("fin", role="finance"), await person("asha", 500_00)
    reference = await ask(100_00)
    await asha.post(f"/v1/payments/{reference}/pay")
    await shop.post(f"/v1/merchant/payments/{reference}/refunds", {"amount": 30_00})
    result = (await finance.post("/v1/admin/reconciliations")).json()
    assert result["findings"] == [] and result["checked"]["transactions"] == 3
    # With the owner's rights, behind the application's back.
    await db.execute("UPDATE pay.ledger_accounts SET balance = balance + 7 WHERE kind = 'merchant'")
    await db.execute("UPDATE pay.payments SET refunded = 4000")
    result = (await finance.post("/v1/admin/reconciliations")).json()
    assert {(f["check"], f["difference"]) for f in result["findings"]} == {
        ("balance_differs_from_entries", 7),
        ("refund_differs_from_ledger", 10_00),
    }


async def test_api_key_is_shown_once_and_cannot_create_keys(api, shop, db):
    made = (await shop.post("/v1/merchant/keys", {"name": "Till"})).json()
    key = {"Authorization": f"Bearer {made['key']}"}
    assert "key" not in (await shop.get("/v1/merchant/keys")).json()[0]
    stored = await db.fetchval("SELECT key_hash FROM pay.api_keys")
    assert stored == hashlib.sha256(made["key"].encode()).digest()
    body = {"amount": 500, "description": "Tea", "order_ref": "A-1"}
    headers = {**key, "Idempotency-Key": "order-A-1"}
    for _ in range(2):  # the shop's software retries
        reply = await api.post("/v1/merchant/payments", json=body, headers=headers)
        assert reply.status_code == 201
    assert await db.fetchval("SELECT count(*) FROM pay.payments") == 1
    assert (await api.get("/v1/merchant/keys", headers=key)).status_code == 403
    assert (await api.get("/v1/wallet", headers=key)).status_code == 401
    await shop.send("DELETE", f"/v1/merchant/keys/{made['id']}")
    assert (await api.get("/v1/merchant", headers=key)).status_code == 401


async def test_password_change_ends_other_sessions(api, person):
    asha = await person("asha")
    other = (await login(api, email=asha.email)).json()
    body = {"current": "wrong wrong wrong wrong", "new": "nine loud drums at dusk"}
    assert (await asha.post("/v1/auth/password", body)).status_code == 422
    body["current"] = PASSWORD
    assert len((await asha.get("/v1/auth/sessions")).json()) == 2
    assert (await asha.post("/v1/auth/password", body)).status_code == 204
    assert (await asha.get("/v1/wallet")).status_code == 200
    headers = {"Authorization": f"Bearer {other['access_token']}"}
    assert (await api.get("/v1/wallet", headers=headers)).status_code == 401
    assert (await login(api, email=asha.email, password=body["new"])).status_code == 200


async def test_service_serves_only_its_routes(start):
    for service, yes, no in (
        ("auth", "/v1/auth/validate", "/v1/wallet"),
        ("payments", "/v1/wallet", "/v1/auth/validate"),
    ):
        api = await start(service=service)
        assert (await api.get(yes)).status_code == 401
        assert (await api.get(no)).status_code == 404


# Webhooks


class Receiver:
    """A real HTTP server, as a merchant might run."""

    def __init__(self) -> None:
        self.received, self.status = [], 200

    async def __aenter__(self):
        self.server = await asyncio.start_server(self._answer, "127.0.0.1", 0)
        self.url = f"http://127.0.0.1:{self.server.sockets[0].getsockname()[1]}/hook"
        return self

    async def __aexit__(self, *_):
        self.server.close()

    async def _answer(self, reader, writer):
        head = (await reader.readuntil(b"\r\n\r\n")).decode()
        headers = dict(line.split(": ", 1) for line in head.split("\r\n")[1:] if line)
        headers = {k.lower(): v for k, v in headers.items()}
        body = await reader.readexactly(int(headers["content-length"]))
        self.received.append((headers, body))
        writer.write(f"HTTP/1.1 {self.status} X\r\nContent-Length: 0\r\n\r\n".encode())
        await writer.drain()
        writer.close()


async def test_webhook_is_signed_retried_and_delivered(api, person, shop, ask, db, make_settings):
    targets = Targets(allow_private=True)
    api.app.state.services.merchants.targets = targets
    sender = Dispatcher(api.app.state.database, make_secrets(make_settings()), targets)
    asha = await person("asha", 500_00)
    async with Receiver() as receiver, httpx.AsyncClient(timeout=5) as client:
        hook = (await shop.post("/v1/merchant/webhooks", {"url": receiver.url})).json()
        reference = await ask(5_00)
        await asha.post(f"/v1/payments/{reference}/pay")
        receiver.status = 500
        assert await sender.send_waiting(client) == 1
        assert await sender.send_waiting(client) == 0  # waits before trying again
        receiver.status = 200
        await db.execute("UPDATE pay.webhook_deliveries SET next_at = now()")
        assert await sender.send_waiting(client) == 1
    assert len(receiver.received) == 2
    headers, body = receiver.received[-1]
    event = json.loads(body)
    assert event["type"] == "payment.completed" and event["data"]["reference"] == reference
    stamp, signature = (part.split("=", 1)[1] for part in headers["kavach-signature"].split(","))
    expected = hmac.new(hook["secret"].encode(), f"{stamp}.".encode() + body, hashlib.sha256)
    assert signature == expected.hexdigest()
    listed = (await shop.get("/v1/merchant/webhooks")).json()["deliveries"][0]
    assert (listed["state"], listed["attempts"]) == ("delivered", 2)
    assert listed["last_result"] == "HTTP 200"


async def test_failed_payment_announces_nothing(person, shop, ask, db):
    made = await shop.post("/v1/merchant/webhooks", {"url": "https://shop.example/hook"})
    assert made.status_code == 201
    poor = await person("poor")
    assert (await poor.post(f"/v1/payments/{await ask()}/pay")).status_code == 409
    assert await db.fetchval("SELECT count(*) FROM pay.webhook_deliveries") == 0


async def test_webhooks_cannot_reach_inside():
    strict = Targets(allow_private=False)
    for url in ("http://shop.example/", "https://u:p@shop.example/", "https://", "ftp://x", "x"):
        with pytest.raises(Exception, match="bad_url"):
            strict.check(url)
    for host in ("localhost", "127.0.0.1", "10.0.0.5", "169.254.169.254", "[::1]", "2130706433"):
        # Some systems refuse to look up the last one at all, which is just as good.
        with pytest.raises((ValueError, OSError)):
            await strict.resolve(f"https://{host}/")
