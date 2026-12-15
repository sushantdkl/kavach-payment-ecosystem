"""Sends webhooks from the outbox. Runs as its own process, away from customer requests."""

import asyncio
import contextlib
import hashlib
import hmac
import ipaddress
import json
import logging
import socket
import time
from urllib.parse import urlsplit

import httpx

from ...application.ports import Secrets
from ...domain.errors import invalid
from ..database.connection import Database

log = logging.getLogger("kavach_pay.webhooks")
MAX_ATTEMPTS = 8
SEND_SECONDS = 5.0


class Targets:
    """Merchants choose these addresses, so they must not reach inside our own network."""

    def __init__(self, allow_private: bool) -> None:
        self._allow_private = allow_private

    def check(self, url: str) -> None:
        try:
            parts = urlsplit(url)
            valid = bool(parts.hostname) and parts.port != 0
        except ValueError:
            valid = False
        if not valid or parts.username or parts.password or parts.fragment:
            message = "Enter a full address, such as https://shop.example/hook."
            raise invalid("bad_url", message, "url")
        if parts.scheme != "https" and not (self._allow_private and parts.scheme == "http"):
            raise invalid("bad_url", "The address must start with https://.", "url")

    async def resolve(self, url: str) -> str:
        """The exact address to connect to. Raises when it is not a public one."""
        parts = urlsplit(url)
        port = parts.port or (443 if parts.scheme == "https" else 80)
        loop = asyncio.get_running_loop()
        found = await loop.getaddrinfo(parts.hostname, port, type=socket.SOCK_STREAM)
        address = ipaddress.ip_address(found[0][4][0])
        if not self._allow_private and (not address.is_global or address.is_multicast):
            raise ValueError("the address is not public")
        return f"[{address}]" if address.version == 6 else str(address)


def sign(secret: str, timestamp: int, body: bytes) -> str:
    mac = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256)
    return f"t={timestamp},v1={mac.hexdigest()}"


class Dispatcher:
    def __init__(self, database: Database, secrets: Secrets, targets: Targets) -> None:
        self._db, self._secrets, self._targets = database, secrets, targets

    async def run(self, stop: asyncio.Event) -> None:
        async with httpx.AsyncClient(timeout=SEND_SECONDS, follow_redirects=False) as client:
            while not stop.is_set():
                try:
                    sent = await self.send_waiting(client)
                except Exception:
                    log.exception("could not read the outbox")
                    sent = 0
                if not sent:
                    with contextlib.suppress(TimeoutError):
                        await asyncio.wait_for(stop.wait(), 1.0)

    async def send_waiting(self, client: httpx.AsyncClient, limit: int = 10) -> int:
        # Claimed by moving next_at forward. If this process dies, the row becomes due again, so
        # a webhook can arrive twice but is never lost. Receivers use the delivery ID.
        async with self._db.connection() as conn:
            rows = await conn.fetch(
                """UPDATE pay.webhook_deliveries d
                   SET attempts = attempts + 1,
                       next_at = now() + make_interval(secs => 30 * power(2, attempts))
                   FROM pay.webhooks w
                   WHERE w.id = d.webhook_id AND d.id IN (
                     SELECT id FROM pay.webhook_deliveries
                     WHERE state = 'waiting' AND next_at <= now()
                     ORDER BY next_at LIMIT $1 FOR UPDATE SKIP LOCKED)
                   RETURNING d.id, d.webhook_id, d.topic, d.payload, d.attempts, d.created_at,
                             w.url, w.removed_at IS NOT NULL AS removed""",
                limit,
            )
        await asyncio.gather(*(self._deliver(client, row) for row in rows))
        return len(rows)

    async def _deliver(self, client: httpx.AsyncClient, row) -> None:
        delivered, result = False, "webhook removed"
        if not row["removed"]:
            delivered, result = await self._send(client, row)
        finished = delivered or row["removed"] or row["attempts"] >= MAX_ATTEMPTS
        state = "delivered" if delivered else "failed" if finished else "waiting"
        async with self._db.connection() as conn:
            await conn.execute(
                """UPDATE pay.webhook_deliveries SET state = $2, last_result = $3,
                     finished_at = CASE WHEN $4 THEN now() END
                   WHERE id = $1""",
                row["id"],
                state,
                result,
                finished,
            )
        fields = {"delivery": row["id"], "state": state, "result": result}
        log.info("webhook", extra={"fields": fields})

    async def _send(self, client: httpx.AsyncClient, row) -> tuple[bool, str]:
        event = {"id": str(row["id"]), "type": row["topic"], "data": row["payload"]}
        body = json.dumps({**event, "created_at": row["created_at"].isoformat()}).encode()
        secret = self._secrets.webhook_secret(row["webhook_id"])
        parts = urlsplit(row["url"])
        try:
            address = await self._targets.resolve(row["url"])
            port = f":{parts.port}" if parts.port else ""
            # Connect to the address that was checked. Looking the name up again could give
            # a different one.
            request = client.build_request(
                "POST",
                parts._replace(netloc=address + port).geturl(),
                content=body,
                headers={
                    "Host": parts.netloc,
                    "Content-Type": "application/json",
                    "Kavach-Signature": sign(secret, int(time.time()), body),
                },
                extensions={"sni_hostname": parts.hostname},
            )
            reply = await client.send(request, stream=True)  # the reply's body is never read
            await reply.aclose()
            return 200 <= reply.status_code < 300, f"HTTP {reply.status_code}"
        except (httpx.HTTPError, OSError, ValueError) as exc:
            return False, f"{type(exc).__name__}: {exc}"[:200]
