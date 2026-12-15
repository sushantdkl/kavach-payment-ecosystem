"""Wraps every request: ID, measurement, concurrency limit, body limit, timeout, log line."""

import asyncio
import json
import logging
import re
import uuid
from collections.abc import Iterable
from typing import Protocol

from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from ..application.context import request_id

log = logging.getLogger("kavach_pay.request")
SAFE_ID = re.compile(r"[A-Za-z0-9._-]{8,64}")
METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
# Reads every entry, so it takes longer as the ledger grows. Only staff may ask for it.
WHOLE_LEDGER = ("POST", "/v1/admin/reconciliations")
WHOLE_LEDGER_SECONDS = 120.0
HEADERS = [
    (b"cache-control", b"no-store"),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
]


class Meter(Protocol):
    def arrived(self, method: str, route: str) -> int: ...
    def refused(self, reason: str) -> None: ...
    def finished(self, method: str, route: str, status: int, started_ns: int) -> int: ...


class RouteNames:
    """Turns /v1/payments/pay_123 into /v1/payments/{reference} before the request is handled.

    Unknown paths share one name, so a scanner cannot create new series."""

    def __init__(self, templates: Iterable[str]) -> None:
        self._fixed = {t for t in templates if "{" not in t}
        changing = [t for t in templates if "{" in t]
        self._patterns = [(re.compile(re.sub(r"\{[^}]+\}", "[^/]+", t)), t) for t in changing]

    def name(self, path: str) -> str:
        if path in self._fixed:
            return path
        return next((t for pattern, t in self._patterns if pattern.fullmatch(path)), "unmatched")


class RequestMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        meter: Meter,
        routes: RouteNames,
        max_in_flight: int,
        timeout_seconds: float,
        max_body_bytes: int,
    ) -> None:
        self.app, self.meter, self.routes = app, meter, routes
        self.max_in_flight, self.max_body_bytes = max_in_flight, max_body_bytes
        self.timeout_seconds = timeout_seconds
        self.in_flight = 0

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope["headers"])
        offered = headers.get(b"x-request-id", b"").decode("latin-1")
        rid = offered if SAFE_ID.fullmatch(offered) else uuid.uuid4().hex
        token = request_id.set(rid)
        route = self.routes.name(scope["path"])
        method = scope["method"] if scope["method"] in METHODS else "OTHER"
        whole = (method, route) == WHOLE_LEDGER
        longest = max(self.timeout_seconds, WHOLE_LEDGER_SECONDS) if whole else self.timeout_seconds
        started = self.meter.arrived(method, route)
        status = 0

        async def send_out(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                extra = [(b"x-request-id", rid.encode()), *HEADERS]
                message = {**message, "headers": [*message["headers"], *extra]}
            await send(message)

        async def refuse(code: int, name: str, text: str) -> None:
            self.meter.refused(name)
            body = json.dumps({"error": {"code": name, "message": text}, "request_id": rid})
            reply = [(b"content-type", b"application/json"), (b"retry-after", b"1")]
            reply.append((b"content-length", str(len(body)).encode()))
            await send_out({"type": "http.response.start", "status": code, "headers": reply})
            await send_out({"type": "http.response.body", "body": body.encode()})

        received = 0

        async def receive_limited() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > self.max_body_bytes:
                raise HTTPException(413)
            return message

        try:
            if self.in_flight >= self.max_in_flight:
                await refuse(503, "overloaded", "The service is busy. Try again shortly.")
                return
            self.in_flight += 1
            try:
                async with asyncio.timeout(longest):
                    await self.app(scope, receive_limited, send_out)
            except TimeoutError:
                if status:
                    raise
                await refuse(503, "timeout", "The service took too long. Try again shortly.")
            finally:
                self.in_flight -= 1
        finally:
            final = status or 500
            elapsed = self.meter.finished(method, route, final, started)
            fields = {"method": method, "route": route, "status": final}
            log.info("request", extra={"fields": {**fields, "ms": round(elapsed / 1e6, 1)}})
            request_id.reset(token)
