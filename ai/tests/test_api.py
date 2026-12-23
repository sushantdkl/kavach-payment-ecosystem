from datetime import UTC, datetime

import asyncpg
import httpx
import pytest

from kavach_ai.domain.entities import Window
from kavach_ai.domain.statistics.percentiles import summarise
from kavach_ai.infrastructure.persistence.reports import Reports
from kavach_ai.presentation.api import create_api

TOKEN = "a token for tests only, long enough"
READS = (
    "telemetry",
    "forecasts",
    "decisions",
    "decisions?changes=true",
    "scalings",
    "models",
    "training-status",
)


@pytest.fixture
async def api(store):
    app = create_api(Reports(store.pool), store, TOKEN, asyncpg.CheckViolationError)
    headers = {"Authorization": f"Bearer {TOKEN}", "X-Actor": "staff-1"}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://ai", headers=headers
    ) as client:
        yield client


async def test_only_the_website_may_call(api):
    for token in ("", "Bearer ", "Bearer wrong", f"Basic {TOKEN}"):
        reply = await api.get("/v1/services", headers={"Authorization": token})
        assert reply.status_code == 401
    assert (await api.get("/livez")).status_code == 200
    path = "/v1/cluster-events"
    assert (await api.get(path, headers={"Authorization": ""})).status_code == 401
    assert (await api.get(path)).status_code == 503


async def test_empty_reports_are_empty_not_invented(api):
    service = (await api.get("/v1/services")).json()[0]
    assert service["name"] == "pay" and service["windows"] == 0
    assert service["latest"] is service["decision"] is service["capacity"] is None
    for path in READS:
        assert (await api.get(f"/v1/services/pay/{path}")).status_code == 200, path
    assert (await api.get("/v1/services/pay/telemetry")).json()["points"] == []
    status = (await api.get("/v1/services/pay/training-status")).json()
    assert (status["state"], status["new_windows"], status["last"]) == ("not_enough_data", 0, None)
    assert status["rule"]["fewest"] == 720
    assert (await api.get("/v1/services/other/models")).status_code == 404
    assert (await api.get("/v1/runs")).json() == (await api.get("/v1/events")).json() == []


async def test_telemetry_shows_what_was_measured(api, store):
    latency = summarise([10.0] * 90 + [200.0] * 10)
    w = Window("pay", datetime.now(UTC), 5, 100, 100, 3, 1, 20, latency, {"a": 100}, 2, 0, 2, 0.3)
    await store.add_window(w, "steady", 0.4, False, None)
    point = (await api.get("/v1/services/pay/telemetry")).json()["points"][0]
    assert (point["p50_ms"], point["p95_ms"], point["demand"]) == (10, 200, 20)
    assert (await store.recent_windows("pay", 5)) == [w]  # stored and read without loss


async def test_operator_changes_are_checked_and_recorded(api, db):
    path = "/v1/services/pay"
    body = {"mode": "active", "headroom": 0.1, "manual": 4, "manual_minutes": 5}
    assert (await api.patch(path, json=body)).status_code == 204
    service = (await api.get("/v1/services")).json()[0]
    assert (service["mode"], service["manual"]) == ("active", 4)
    assert service["headroom"] == pytest.approx(0.1)
    await api.patch(path, json={"headroom": "adaptive", "manual": 0})
    service = (await api.get("/v1/services")).json()[0]
    assert service["headroom"] is service["manual"] is service["manual_until"] is None
    for wrong in (
        {},
        {"mode": "fast"},
        {"headroom": 0.9},
        {"largest": 0},
        {"name": "x"},
        {"smallest": 9, "largest": 2},
    ):
        assert (await api.patch(path, json=wrong)).status_code == 422, wrong
    events = (await api.get("/v1/events")).json()
    assert [(e["actor"], e["action"]) for e in events] == [("staff-1", "settings_changed")] * 2


async def test_training_can_be_asked_for_once(api):
    path = "/v1/services/pay/trainings"
    assert (await api.post(path)).status_code == 202
    assert (await api.post(path)).status_code == 409
    assert (await api.get(path)).json()[0]["asked_by"] == "staff-1"
    reply = await api.post("/v1/services/pay/models/roll-back")
    assert reply.json() == {"model": None}
