"""Our own request measurements: correct, bounded, safe and cheap."""

import time

import httpx
from prometheus_client import REGISTRY

from kavach_pay.infrastructure.monitoring.observations import RequestMeter
from kavach_pay.infrastructure.monitoring.ops import Health, OpsServer

from .conftest import login, register


def rows(found):
    return [dict(zip(found["fields"], r, strict=True)) for r in found["observations"]]


def use(meter, status=200):
    meter.finished("GET", "/x", status, meter.arrived("GET", "/x"))


def test_duration_matches_the_time_that_passed():
    meter, waits = RequestMeter("auth", "pod-1", 100), (0.0, 0.02, 0.05)
    for wanted in waits:
        started = meter.arrived("GET", "/x")
        time.sleep(wanted)
        meter.finished("GET", "/x", 200, started)
    measured = [r["duration_us"] / 1e6 for r in rows(meter.since(0))]
    for wanted, got in zip(waits, measured, strict=True):
        assert wanted - 0.001 <= got < wanted + 0.05


def test_reading_continues_where_it_stopped_and_reports_loss():
    meter = RequestMeter("auth", "pod-1", 5)
    for _ in range(3):
        use(meter)
    first = meter.since(0)
    assert (first["last"], first["lost"], len(first["observations"])) == (3, 0, 3)
    assert meter.since(3)["observations"] == [] and meter.since(3)["last"] == 3
    for _ in range(9):
        use(meter)
    later = meter.since(3)  # 4..12 were made, only 8..12 are still held
    assert (later["lost"], later["last"], later["arrivals"]) == (4, 12, {"GET /x": 12})


def test_outcomes():
    meter = RequestMeter("auth", "pod-1", 10)
    for status in (200, 303, 401, 429, 500, 503):
        use(meter, status)
    wanted = ["ok", "ok", "refused", "refused", "failed", "failed"]
    assert [r["outcome"] for r in rows(meter.since(0))] == wanted


async def test_real_requests_are_observed_without_personal_data(api, person, ask):
    meter = api.app.state.meter
    asha = await person("asha", 500_00)
    reference, last = await ask(), None
    last = meter.since(0)["last"]
    await asha.post(f"/v1/payments/{reference}/pay")
    await asha.get("/v1/nothing/here")
    found = rows(meter.since(last))
    assert [(r["endpoint"], r["status"]) for r in found] == [
        ("POST /v1/payments/{reference}/pay", 201),
        ("GET unmatched", 404),
    ]
    text = str(meter.since(0))
    assert reference not in text and "asha" not in text


async def test_our_counts_equal_prometheus_counts(api):
    labels = {"method": "POST", "route": "/v1/auth/login"}

    def theirs():
        name = "http_request_duration_seconds"
        return [REGISTRY.get_sample_value(f"{name}_{k}", labels) or 0 for k in ("count", "sum")]

    await register(api)
    meter, before = api.app.state.meter, theirs()
    last = meter.since(0)["last"]
    for _ in range(10):
        await login(api)
    ours = [r["duration_us"] / 1e6 for r in rows(meter.since(last))]
    count, total = (a - b for a, b in zip(theirs(), before, strict=True))
    assert len(ours) == count == 10
    assert abs(sum(ours) - total) < 0.001


def test_observations_are_served_on_the_operations_port(database_url):
    meter = RequestMeter("auth", "pod-1", 10)
    use(meter)
    ops = OpsServer(Health(), database_url, "127.0.0.1", 0, meter)
    ops.start()
    try:
        url = f"http://127.0.0.1:{ops.port}/observations"
        assert len(httpx.get(url).json()["observations"]) == 1
        assert httpx.get(f"{url}?after=1").json()["observations"] == []
    finally:
        ops.stop()


def test_measuring_costs_little():
    """Loose, because a busy computer must not fail the test. docs/algorithms has the real cost."""
    meter = RequestMeter("auth", "pod-1", 1000)
    started = time.perf_counter()
    for _ in range(5000):
        use(meter)
    assert (time.perf_counter() - started) / 5000 < 0.0005
