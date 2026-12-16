"""Scripted sandbox customers. They use the same public API as a person in a browser, and every
limit of the platform applies to them. Nothing here can contact another system."""

import asyncio
import hashlib
import json
import logging
import random
import secrets
import time
import uuid
from collections import deque
from itertools import pairwise
from pathlib import Path

import aiohttp

log = logging.getLogger("experiments")
AUTH, PAY = "http://backend-auth:8000", "http://backend-payments:8000"  # this cluster only
PASSWORD_LENGTH = 24
RUPEE = 100


def address(number: int) -> str:
    """198.18.0.0/15 is reserved for tests of networks (RFC 2544); it belongs to nobody."""
    return f"198.{18 + (number >> 16) % 2}.{(number >> 8) % 256}.{number % 256}"


class Person:
    def __init__(self, number: int, password: str) -> None:
        self.number, self.password = number, password
        self.email = f"customer{number:05d}@sandbox.example"
        self.access = self.refresh = ""
        self.expires = 0.0

    @property
    def bearer(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.access}", "X-Forwarded-For": address(self.number)}

    def keep(self, tokens: dict) -> None:
        self.access, self.refresh = tokens["access_token"], tokens["refresh_token"]
        self.expires = time.time() + tokens["expires_in"]


class People:
    """`signers` only sign in and out. `payers` stay signed in and pay. `shops` own a merchant."""

    def __init__(self, password: str, pin: str, signers: int, payers: int, shops: int) -> None:
        self.pin = pin
        self.signers = [Person(i, password) for i in range(signers)]
        self.payers = [Person(50_000 + i, password) for i in range(payers)]
        self.shops = [Person(90_000 + i, password) for i in range(shops)]
        # Approves the shops, as a member of staff would. `cluster.py sandbox` gives the role.
        self.staff = Person(99_999, password)
        self.sessions: deque[dict] = deque(maxlen=500)  # sessions of signers, for later requests
        # Payment requests that nobody has paid yet, with their amounts.
        self.open: deque[tuple[str, int]] = deque(maxlen=500)

    @property
    def everyone(self) -> list[Person]:
        return [*self.signers, *self.payers, *self.shops, self.staff]

    # Preparing

    async def prepare(self, created: Path) -> None:
        """Creates what is missing through the real API."""
        timeout = aiohttp.ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout) as http:
            gate = asyncio.Semaphore(6)

            async def create(person: Person) -> None:
                body = {
                    "email": person.email,
                    "full_name": f"Sandbox {person.number}",
                    "password": person.password,
                }
                await self._until_done(http, gate, f"{AUTH}/v1/auth/register", body, person, 409)

            # Hashing that many passwords takes minutes, so a later campaign does not repeat it.
            if not created.exists():  # noqa: ASYNC240 - before any measurement
                await asyncio.gather(*(create(p) for p in self.everyone))
                created.write_text("yes")  # noqa: ASYNC240
            for person in self.payers + self.shops:
                await self.sign_in(http, person)
            pins = created.with_name("pins")
            if not pins.exists():
                for person in self.payers:
                    await self._set_pin(http, person)
                pins.write_text("yes")
            for person in self.payers:
                body = {"amount": 100_000 * RUPEE}
                # Refused when today's limit is used already, which is fine.
                await self._post(http, "/v1/wallet/top-ups", person, body)
            for person in self.shops:
                body = {"name": f"Sandbox shop {person.number}", "category": "Groceries"}
                await self._post(http, "/v1/merchant", person, body)
            await self._approve_shops(http)

    async def _set_pin(self, http, person: Person) -> None:
        body = {"password": person.password, "pin": self.pin}
        async with http.put(f"{AUTH}/v1/auth/pin", json=body, headers=person.bearer) as reply:
            reply.raise_for_status()

    async def _approve_shops(self, http) -> None:
        while True:
            await self.sign_in(http, self.staff)
            url = f"{PAY}/v1/admin/merchants?status=pending"
            async with http.get(url, headers=self.staff.bearer) as reply:
                if reply.status == 200:
                    waiting = (await reply.json())["items"]
                    break
            log.info("waiting until %s is an administrator", self.staff.email)
            await asyncio.sleep(10)
        for shop in waiting:
            url = f"{PAY}/v1/admin/merchants/{shop['id']}/status"
            body = {"status": "approved"}
            async with http.put(url, json=body, headers=self.staff.bearer) as reply:
                reply.raise_for_status()

    async def _until_done(self, http, gate, url, body, person, fine) -> None:
        for attempt in range(12):
            async with gate:
                try:
                    headers = {"X-Forwarded-For": address(person.number)}
                    async with http.post(url, json=body, headers=headers) as reply:
                        if reply.status < 300 or reply.status == fine:
                            return
                        problem = f"{reply.status} {await reply.text()}"
                except (aiohttp.ClientError, TimeoutError) as exc:
                    problem = repr(exc)
            await asyncio.sleep(min(2**attempt, 20))
        raise RuntimeError(f"could not prepare {person.email}: {problem}")

    async def sign_in(self, http, person: Person) -> None:
        body = {"email": person.email, "password": person.password}
        for attempt in range(12):
            headers = {"X-Forwarded-For": address(person.number)}
            async with http.post(f"{AUTH}/v1/auth/login", json=body, headers=headers) as reply:
                if reply.status == 200:
                    return person.keep(await reply.json())
            await asyncio.sleep(min(2**attempt, 20))
        raise RuntimeError(f"{person.email} could not sign in")

    async def keep_signed_in(self) -> None:
        """Renews the sessions of payers and shops in the background, a few each second."""
        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(timeout=timeout) as http:
            while True:
                soon = time.time() + 240
                due = [p for p in self.payers + self.shops if p.expires < soon][:2]
                for person in due:
                    try:
                        body = {"refresh_token": person.refresh}
                        async with http.post(
                            f"{AUTH}/v1/auth/refresh", json=body, headers=person.bearer
                        ) as reply:
                            if reply.status == 200:
                                person.keep(await reply.json())
                                continue
                        await self.sign_in(http, person)
                    except (aiohttp.ClientError, TimeoutError, RuntimeError):
                        pass  # tried again in the next round
                await asyncio.sleep(1)

    async def _post(self, http, path: str, person: Person, body: dict | None = None) -> tuple:
        headers = {**person.bearer, "Idempotency-Key": uuid.uuid4().hex}
        async with http.post(f"{PAY}{path}", json=body, headers=headers) as reply:
            return reply.status, await reply.json(content_type=None)

    async def stock(self, action: str, count: int) -> None:
        """What an action uses up, made before a run. Made during the run, 900 sign-ins would hide
        what 600 sign-outs cost."""
        make, kept = {
            "logout": (self.login, self.sessions),
            "pay": (self.ask, self.open),
            "look": (self.ask, self.open),
        }[action]
        r = random.Random()
        timeout = aiohttp.ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout) as http:
            for _ in range(5 * count):
                if len(kept) >= count:
                    return
                await make(http, r)
        raise RuntimeError(f"{action}: only {len(kept)} of {count} could be prepared")

    # What customers do on the sign-in service

    async def login(self, http, r: random.Random) -> tuple[str, int]:
        person = r.choice(self.signers)
        body = {"email": person.email, "password": person.password}
        headers = {"X-Forwarded-For": address(person.number)}
        async with http.post(f"{AUTH}/v1/auth/login", json=body, headers=headers) as reply:
            if reply.status == 200:
                self.sessions.append(await reply.json())
            return "login", reply.status

    async def validate(self, http, r: random.Random) -> tuple[str, int]:
        if not self.sessions:
            return await self.login(http, r)
        headers = {"Authorization": f"Bearer {r.choice(self.sessions)['access_token']}"}
        async with http.get(f"{AUTH}/v1/auth/validate", headers=headers) as reply:
            await reply.read()
            return "validate", reply.status

    async def renew(self, http, r: random.Random) -> tuple[str, int]:
        if not self.sessions:
            return await self.login(http, r)
        session = self.sessions.popleft()  # a refresh token works once
        body = {"refresh_token": session["refresh_token"]}
        async with http.post(f"{AUTH}/v1/auth/refresh", json=body) as reply:
            if reply.status == 200:
                self.sessions.append(await reply.json())
            return "refresh", reply.status

    async def logout(self, http, r: random.Random) -> tuple[str, int]:
        if not self.sessions:
            return await self.login(http, r)
        headers = {"Authorization": f"Bearer {self.sessions.popleft()['access_token']}"}
        async with http.post(f"{AUTH}/v1/auth/logout", headers=headers) as reply:
            await reply.read()
            return "logout", reply.status

    # What customers and shops do on the payment service

    async def wallet(self, http, r: random.Random) -> tuple[str, int]:
        return await self._get(http, "wallet", "/v1/wallet", r.choice(self.payers))

    async def history(self, http, r: random.Random) -> tuple[str, int]:
        return await self._get(http, "history", "/v1/transactions?limit=20", r.choice(self.payers))

    async def look(self, http, r: random.Random) -> tuple[str, int]:
        if not self.open:
            return await self.ask(http, r)
        return await self._get(
            http, "look", f"/v1/payments/{r.choice(self.open)[0]}", r.choice(self.payers)
        )

    async def _get(self, http, name: str, path: str, person: Person) -> tuple[str, int]:
        async with http.get(f"{PAY}{path}", headers=person.bearer) as reply:
            await reply.read()
            return name, reply.status

    async def transfer(self, http, r: random.Random) -> tuple[str, int]:
        sender, receiver = r.sample(self.payers, 2)
        amount = r.randint(1, 50) * RUPEE
        body = {"to": receiver.email, "amount": amount, "note": "Sandbox", "pin": self.pin}
        status, _ = await self._post(http, "/v1/transfers", sender, body)
        return "transfer", status

    async def ask(self, http, r: random.Random) -> tuple[str, int]:
        body = {"amount": r.randint(1, 50) * RUPEE, "description": "Sandbox order"}
        status, reply = await self._post(http, "/v1/merchant/payments", r.choice(self.shops), body)
        if status == 201:
            self.open.append((reply["reference"], body["amount"]))
        return "ask", status

    async def pay(self, http, r: random.Random) -> tuple[str, int]:
        if not self.open:
            return await self.ask(http, r)
        reference, amount = self.open.popleft()
        body = {"amount": amount, "pin": self.pin}
        path = f"/v1/payments/{reference}/pay"
        status, _ = await self._post(http, path, r.choice(self.payers), body)
        return "pay", status

    # Attack-like requests, sent only to our own cluster

    async def wrong_password(self, http, r: random.Random) -> tuple[str, int]:
        person = r.choice(self.signers)
        body = {"email": person.email, "password": f"wrong guess {r.random()}"}
        headers = {"X-Forwarded-For": address(r.randrange(100_000, 130_000))}
        async with http.post(f"{AUTH}/v1/auth/login", json=body, headers=headers) as reply:
            await reply.read()
            return "wrong_password", reply.status

    async def false_token(self, http, r: random.Random) -> tuple[str, int]:
        base, path = r.choice([(AUTH, "/v1/auth/validate"), (PAY, "/v1/wallet")])
        return await self._probe(http, f"{base}{path}", {"Authorization": "Bearer not.a.token"})

    async def guess_reference(self, http, r: random.Random) -> tuple[str, int]:
        path = f"{PAY}/v1/payments/pay_{r.getrandbits(80):020x}"
        return await self._probe(http, path, r.choice(self.payers).bearer)

    async def false_token_auth(self, http, r: random.Random) -> tuple[str, int]:
        headers = {"Authorization": "Bearer not.a.token"}
        return await self._probe(http, f"{AUTH}/v1/auth/validate", headers)

    async def _probe(self, http, url: str, headers: dict) -> tuple[str, int]:
        async with http.get(url, headers=headers) as reply:
            await reply.read()
            return "probe", reply.status


MIXES = {
    "backend-auth": {"login": 40, "validate": 40, "renew": 12, "logout": 8},
    "backend-payments": {
        "wallet": 28, "history": 14, "look": 14, "transfer": 18, "ask": 13, "pay": 13,
    },
}  # fmt: skip
ATTACKS = {
    "attack_credentials": {"backend-auth": "wrong_password", "backend-payments": "guess_reference"},
    "attack_probing": {"backend-auth": "false_token_auth", "backend-payments": "guess_reference"},
}


def load_secrets(folder: Path) -> tuple[str, str]:
    """Derive the automated test credential in memory from the sandbox secret."""
    file = folder / "people.json"
    if not file.exists():
        file.write_text(json.dumps({"password": secrets.token_urlsafe(PASSWORD_LENGTH)}))
    password = json.loads(file.read_text())["password"]
    for counter in range(1000):
        digest = hashlib.sha256(f"experiment-pin:{counter}:{password}".encode()).digest()
        pin = f"{int.from_bytes(digest[:4]) % 10000:04d}"
        steps = {(int(b) - int(a)) % 10 for a, b in pairwise(pin)}
        if len(steps) > 1 and pin[:2] != pin[2:]:
            return password, pin
    raise RuntimeError("Cannot prepare sandbox PIN")
