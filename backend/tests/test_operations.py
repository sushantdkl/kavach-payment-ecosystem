import asyncio
import json
import logging
import os
import socket
import subprocess
import sys
import threading
import time

import asyncpg
import httpx
import pytest
from prometheus_client import REGISTRY

from kavach_pay.bootstrap.config import Settings
from kavach_pay.infrastructure.database import migrate as migrations
from kavach_pay.infrastructure.monitoring.logs import JsonFormatter
from kavach_pay.infrastructure.monitoring.observations import RequestMeter
from kavach_pay.infrastructure.monitoring.ops import Health, OpsServer

from .conftest import PASSWORD, bearer, login, register


def sample(name: str, **labels) -> float:
    return REGISTRY.get_sample_value(name, labels) or 0.0


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for(check, seconds=15.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if result := check():
                return result
        except httpx.TransportError:
            pass
        time.sleep(0.1)
    raise AssertionError("gave up waiting")


async def test_arrivals_and_completions_are_counted_by_route(api):
    labels = {"method": "POST", "route": "/v1/auth/login"}
    arrived = sample("http_requests_arrived_total", **labels)
    failed = sample("http_requests_completed_total", **labels, status="401")
    await login(api)
    assert sample("http_requests_arrived_total", **labels) == arrived + 1
    assert sample("http_requests_completed_total", **labels, status="401") == failed + 1
    assert sample("http_requests_in_flight") == 0


async def test_unknown_paths_and_methods_cannot_create_new_series(api):
    before = sample("http_requests_arrived_total", method="OTHER", route="unmatched")
    for i in range(5):
        await api.request(f"ODD{i}", f"/wp-admin/{i}")
    after = sample("http_requests_arrived_total", method="OTHER", route="unmatched")
    assert after == before + 5


async def test_logs_hold_a_request_id_and_no_secrets(api, caplog):
    caplog.set_level(logging.DEBUG)
    lines = []

    class Collect(logging.Handler):
        def emit(self, record):
            lines.append(JsonFormatter("test").format(record))

    root = logging.getLogger()
    handler = Collect()
    root.addHandler(handler)
    try:
        await register(api)
        reply = await login(api, headers={"X-Request-ID": "trace-12345"})
        tokens = reply.json()
        body = {"refresh_token": tokens["refresh_token"]}
        await api.post("/v1/auth/refresh", json=body)
        await api.get("/v1/auth/validate", headers=bearer(tokens))
    finally:
        root.removeHandler(handler)
    assert reply.headers["x-request-id"] == "trace-12345"
    entries = [json.loads(line) for line in lines]
    assert any(e.get("request_id") == "trace-12345" and e["message"] == "request" for e in entries)
    text = "\n".join(lines)
    for secret in (PASSWORD, tokens["access_token"], tokens["refresh_token"], "asha@example.com"):
        assert secret not in text


async def test_unsafe_request_id_is_replaced(api):
    reply = await api.get("/.well-known/jwks.json", headers={"X-Request-ID": 'x"} {"forged'})
    assert len(reply.headers["x-request-id"]) == 32
    assert reply.headers["cache-control"] == "no-store"


async def test_lost_database_gives_503_not_500(start):
    api = await start()
    await api.app.state.database.close()
    reply = await login(api)
    assert reply.status_code == 503 and reply.json()["error"]["code"] == "unavailable"


async def test_migrations_run_once_even_when_started_together(owner_url):
    results = await asyncio.gather(*(migrations.migrate(owner_url) for _ in range(4)))
    assert results == [[], [], [], []]


async def test_edited_migration_is_refused(owner_url, tmp_path):
    for script in migrations.FOLDER.glob("*.sql"):
        text = script.read_text(encoding="utf-8")
        (tmp_path / script.name).write_text(text + "\n-- changed", encoding="utf-8")
    with pytest.raises(migrations.MigrationError, match="changed after"):
        await migrations.migrate(owner_url, tmp_path)


async def test_database_itself_refuses_a_second_unused_token(signed_in, db):
    with pytest.raises(asyncpg.UniqueViolationError):
        await db.execute(
            """INSERT INTO auth.refresh_tokens (token_hash, session_id)
               SELECT sha256('x'), id FROM auth.sessions"""
        )


def test_settings_need_exactly_one_key(database_url, private_key):
    for keys in ({}, {"jwt_private_key": private_key, "jwt_private_key_file": "x.pem"}):
        with pytest.raises(ValueError, match="exactly one"):
            Settings(
                _env_file=None,
                database_url=database_url,
                webhook_key="k" * 32,
                pin_key="p" * 32,
                **keys,
            )


def test_secrets_do_not_appear_when_settings_are_printed(make_settings):
    text = repr(make_settings())
    assert "PRIVATE KEY" not in text and "postgresql://" not in text


def test_readiness_reports_database_loss_and_recovery(database_url):
    health, meter = Health(), RequestMeter("all", "pod", 100)
    health.started = True
    ops = OpsServer(health, database_url, "127.0.0.1", 0, meter, probe_seconds=0.1)
    ops.start()
    url = f"http://127.0.0.1:{ops.port}"
    try:
        wait_for(lambda: httpx.get(f"{url}/readyz").status_code == 200)
        ops._url = "postgresql://nobody@127.0.0.1:1/none"
        wait_for(lambda: httpx.get(f"{url}/readyz").status_code == 503)
        assert httpx.get(f"{url}/readyz").json()["problems"] == ["database unreachable"]
        assert httpx.get(f"{url}/livez").status_code == 200  # restarting would not help
        ops._url = database_url
        wait_for(lambda: httpx.get(f"{url}/readyz").status_code == 200)
        health.stopping = True
        assert httpx.get(f"{url}/readyz").json()["problems"] == ["stopping"]
    finally:
        ops.stop()


def test_real_process_stays_ready_while_saturated(database_url, private_key, tmp_path):
    """ADR 0006: load must never look like illness."""
    key = tmp_path / "key.pem"
    key.write_text(private_key)
    port, ops_port = free_port(), free_port()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("JWT_", "DATABASE"))}
    env |= {
        "DATABASE_URL": database_url,
        "JWT_PRIVATE_KEY_FILE": str(key),
        "HOST": "127.0.0.1",
        "PORT": str(port),
        "OPS_PORT": str(ops_port),
        "WEBHOOK_KEY": "k" * 32,
        "PIN_KEY": "p" * 32,
        "LOGIN_ATTEMPTS_PER_ACCOUNT": "100000",
        "LOGIN_ATTEMPTS_PER_ADDRESS": "100000",
    }
    command = [sys.executable, "-m", "kavach_pay", "serve"]
    log = (tmp_path / "out.log").open("w")
    process = subprocess.Popen(command, env=env, cwd=tmp_path, stdout=log, stderr=log)
    base, ops = f"http://127.0.0.1:{port}", f"http://127.0.0.1:{ops_port}"
    try:
        wait_for(lambda: httpx.get(f"{ops}/readyz").status_code == 200)
        body = {"email": "load@example.com", "full_name": "Load", "password": PASSWORD}
        assert httpx.post(f"{base}/v1/auth/register", json=body).status_code in (201, 409)
        stop = threading.Event()
        codes = []

        def customer():
            with httpx.Client(timeout=30) as client:
                while not stop.is_set():
                    wrong = {"email": "load@example.com", "password": "not the right phrase"}
                    codes.append(client.post(f"{base}/v1/auth/login", json=wrong).status_code)

        threads = [threading.Thread(target=customer) for _ in range(40)]
        for t in threads:
            t.start()
        wait_for(lambda: len(codes) > 20)
        busiest = 0.0
        for _ in range(20):
            assert httpx.get(f"{ops}/readyz", timeout=2).status_code == 200
            text = httpx.get(f"{ops}/metrics", timeout=2).text
            row = next(x for x in text.splitlines() if x.startswith("password_hash_pending "))
            busiest = max(busiest, float(row.split()[1]))
            time.sleep(0.05)
        stop.set()
        for t in threads:
            t.join()
        assert busiest > 2, "the service was never saturated, so this proved nothing"
        assert set(codes) == {401}
    finally:
        process.terminate()
        process.wait(15)
        log.close()
