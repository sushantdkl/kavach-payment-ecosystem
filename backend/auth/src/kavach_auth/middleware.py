"""Wraps every request: ID, demand count, concurrency limit, body limit, timeout, log line."""

import asyncio
import json
import logging
import re
import time
import uuid

from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from . import metrics
from .config import Settings
from .logs import request_id

log = logging.getLogger("kavach_auth.request")
SAFE_ID = re.compile(r"[A-Za-z0-9._-]{8,64}")
METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
HEADERS = [
    (b"cache-control", b"no-store"),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
]


class RequestMiddleware:
    def __init__(self, app: ASGIApp, settings: Settings, routes: frozenset[str]) -> None:
        self.app = app
        self.settings = settings
        self.routes = routes
        self.in_flight = 0

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope["headers"])
        offered = headers.get(b"x-request-id", b"").decode("latin-1")
        rid = offered if SAFE_ID.fullmatch(offered) else uuid.uuid4().hex
        token = request_id.set(rid)
        # Unknown paths and methods share one label, so a scanner cannot create new series.
        route = scope["path"] if scope["path"] in self.routes else "unmatched"
        method = scope["method"] if scope["method"] in METHODS else "OTHER"
        metrics.ARRIVED.labels(method, route).inc()
        started = time.perf_counter()
        status = 0

        async def send_out(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                extra = [(b"x-request-id", rid.encode()), *HEADERS]
                message = {**message, "headers": [*message["headers"], *extra]}
            await send(message)

        async def refuse(code: int, name: str, text: str) -> None:
            metrics.REFUSED.labels(name).inc()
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
            if received > self.settings.max_body_bytes:
                raise HTTPException(413)
            return message

        try:
            if self.in_flight >= self.settings.max_in_flight:
                await refuse(503, "overloaded", "The service is busy. Try again shortly.")
                return
            self.in_flight += 1
            metrics.IN_FLIGHT.inc()
            try:
                async with asyncio.timeout(self.settings.request_timeout_seconds):
                    await self.app(scope, receive_limited, send_out)
            except TimeoutError:
                if status:
                    raise
                await refuse(503, "timeout", "The service took too long. Try again shortly.")
            finally:
                self.in_flight -= 1
                metrics.IN_FLIGHT.dec()
        finally:
            elapsed = time.perf_counter() - started
            final = str(status or 500)
            metrics.COMPLETED.labels(method, route, final).inc()
            metrics.DURATION.labels(method, route).observe(elapsed)
            fields = {"method": method, "route": route, "status": int(final)}
            log.info("request", extra={"fields": {**fields, "ms": round(elapsed * 1000, 1)}})
            request_id.reset(token)
