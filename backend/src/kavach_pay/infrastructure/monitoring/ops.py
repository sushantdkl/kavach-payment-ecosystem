"""Health and metrics on their own port and threads (ADR 0006).

A pod that is busy with customers still answers here, so load never looks like illness.
"""

import asyncio
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import asyncpg
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from .observations import RequestMeter

log = logging.getLogger("kavach_pay.ops")


class Health:
    """Readiness is start-up, shutdown and database reachability. It is never load."""

    def __init__(self) -> None:
        self.started = False
        self.stopping = False
        self.database = False

    def problems(self) -> list[str]:
        found = []
        if not self.started:
            found.append("starting")
        if self.stopping:
            found.append("stopping")
        if not self.database:
            found.append("database unreachable")
        return found


class OpsServer:
    def __init__(
        self,
        health: Health,
        database_url: str,
        host: str,
        port: int,
        meter: RequestMeter,
        probe_seconds: float = 5.0,
    ) -> None:
        self.health, self.meter = health, meter
        self._url = database_url
        self._interval = probe_seconds
        self._stop = threading.Event()
        self._http = ThreadingHTTPServer((host, port), self._handler())
        self._http.daemon_threads = True
        self.port = self._http.server_address[1]
        self._threads = [
            threading.Thread(target=self._http.serve_forever, name="ops-http", daemon=True),
            threading.Thread(target=self._probe_forever, name="ops-db-probe", daemon=True),
        ]

    def start(self) -> None:
        for thread in self._threads:
            thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._http.shutdown()
        self._http.server_close()

    def _probe_forever(self) -> None:
        failures = 0
        while not self._stop.is_set():
            try:
                asyncio.run(self._probe())
                failures = 0
                self.health.database = True
            except Exception as exc:
                failures += 1
                # One slow answer is not an outage.
                if failures >= 2 and self.health.database:
                    log.warning("database probe failing", extra={"fields": {"error": repr(exc)}})
                    self.health.database = False
            self._stop.wait(self._interval if self.health.database else 1.0)

    async def _probe(self) -> None:
        conn = await asyncpg.connect(self._url, timeout=3)
        try:
            # Also proves that the migrations have run.
            await conn.fetchval("SELECT 1 FROM pay.payments LIMIT 1", timeout=3)
        finally:
            await conn.close(timeout=3)

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        health, meter = self.health, self.meter

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                path, _, query = self.path.partition("?")
                if path == "/livez":
                    self._reply(200, b'{"status":"alive"}')
                elif path == "/readyz":
                    problems = health.problems()
                    body = {"status": "not ready" if problems else "ready", "problems": problems}
                    self._reply(503 if problems else 200, json.dumps(body).encode())
                elif path == "/metrics":
                    self._reply(200, generate_latest(), CONTENT_TYPE_LATEST)
                elif path == "/observations":
                    after = query.removeprefix("after=")
                    found = meter.since(int(after) if after.isdecimal() else 0)
                    self._reply(200, json.dumps(found, separators=(",", ":")).encode())
                else:
                    self._reply(404, b'{"error":"not found"}')

            def _reply(self, status: int, body: bytes, kind: str = "application/json") -> None:
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args) -> None:
                pass

        return Handler
