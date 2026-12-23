"""The control loop against a real database, with Kubernetes and the pods played by the test."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from kavach_ai.application.ports import Pod, PodReading, Resources, Workload
from kavach_ai.application.use_cases.control import Budget, Controller
from kavach_ai.domain import features
from kavach_ai.infrastructure.kubernetes.client import cores, read_pod
from kavach_ai.infrastructure.persistence.reports import Reports
from kavach_ai.infrastructure.telemetry.pods import PodTelemetry

T0 = datetime(2026, 12, 15, 9, tzinfo=UTC)


class World:
    """A cluster in which pods become ready two rounds after they are asked for."""

    def __init__(self, store, **controller):
        self.now, self.wanted, self.load, self.started = T0, 1, 10, {}
        self.hpa, self.broken, self.asked, self.slow_ms = set(), False, [], 20.0
        self.resources_now = Resources()
        options = {"load_model": None, "budget": Budget(10.0), **controller}
        self.loop = Controller("pay", store, self, self, **options)
        self._pods()

    def _pods(self):
        self.started = {
            f"pay-{i}": self.started.get(f"pay-{i}", self.now) for i in range(self.wanted)
        }

    async def workload(self, service):
        pods = []
        for name, at in self.started.items():
            ready = self.now - at >= timedelta(seconds=10) or at == T0
            pods.append(
                Pod(name, "10.0.0.1", ready, at, at + timedelta(seconds=7) if ready else None)
            )
        return Workload(self.wanted, tuple(pods), 0.25)

    async def scale(self, service, replicas):
        self.asked.append(replicas)
        self.wanted = replicas
        self._pods()

    async def other_scalers(self):
        return self.hpa

    async def read(self, service, pods):
        if self.broken:
            raise httpx.ConnectError("gone")
        n = self.load * 5
        return [PodReading("pay-0", {"GET /x": n}, [self.slow_ms] * n, 0, 0)], 0

    async def resources(self, service):
        return self.resources_now

    async def run(self, rounds, load=None):
        self.load = load if load is not None else self.load
        for _ in range(rounds):
            self.now += timedelta(seconds=5)
            decision = await self.loop.tick(self.now, (self.now - T0).total_seconds())
        return decision


@pytest.fixture
async def capacity(db, store):
    await db.execute(
        """INSERT INTO kavach.capacities (service, per_pod, cpu_limit, objective_ms, detail)
           VALUES ('pay', 20, 0.25, 250, '{}')"""
    )


async def mode(db, value, **more):
    sets = "".join(f", {k} = {v}" for k, v in more.items())
    await db.execute(f"UPDATE kavach.services SET mode = '{value}'{sets}")


async def test_first_round_measures_nothing_and_later_rounds_do(db, store):
    world = World(store)
    await world.run(1)
    assert await db.fetchval("SELECT count(*) FROM kavach.windows") == 0
    await world.run(3)
    rows = await db.fetch("SELECT * FROM kavach.windows ORDER BY ended_at")
    assert [(r["arrivals"], r["load"], r["seconds"]) for r in rows] == [(50, 10, 5)] * 3
    # Without a measured capacity nothing may be decided.
    assert await db.fetchval("SELECT count(*) FROM kavach.decisions") == 0


async def test_shadow_decides_but_changes_nothing(db, store, capacity):
    world = World(store)
    await world.run(4, load=70)
    assert world.asked == [] and world.wanted == 1
    rows = await db.fetch("SELECT * FROM kavach.decisions")
    assert {(r["action"], r["replicas"], r["result"]) for r in rows} == {
        ("scale_up_reactive", 4, "not_applied")
    }
    assert rows[0]["reasons"] == ["no_trusted_forecast", "demand"]
    world.wanted = 4  # the HPA does what Kavach only recommended
    world._pods()
    await world.run(3)
    change = await db.fetchrow("SELECT * FROM kavach.scalings")
    assert (change["before"], change["after"], change["decision_id"]) == (1, 4, None)
    assert all(c["outcome"] is None for c in await Reports(store.pool).changes("pay", 10))


async def test_off_only_measures(db, store, capacity):
    await mode(db, "off")
    await World(store).run(4, load=70)
    assert await db.fetchval("SELECT count(*) FROM kavach.windows") == 3
    assert await db.fetchval("SELECT count(*) FROM kavach.decisions") == 0


async def test_active_scales_up_then_down_and_records_the_pods(db, store, capacity):
    await mode(db, "active")
    world = World(store)
    await world.run(6, load=70)
    assert world.asked == [4]
    change = await db.fetchrow("SELECT * FROM kavach.scalings")
    assert (change["before"], change["after"], change["outcome"]) == (1, 4, "settled")
    assert change["pods"].count('"seconds": 7.0') == 3
    applied = await db.fetchrow("SELECT * FROM kavach.decisions WHERE result = 'applied'")
    assert change["decision_id"] == applied["id"]
    await world.run(60, load=5)
    assert world.asked == [4, 3, 2, 1]
    assert (await store.start_seconds())[:3] == [7, 7, 7]


async def test_never_fights_another_autoscaler(db, store, capacity):
    await mode(db, "active")
    world = World(store)
    world.hpa = {"pay"}
    await world.run(3, load=70)
    assert world.asked == []
    reasons = await db.fetchval("SELECT reasons FROM kavach.decisions LIMIT 1")
    assert "another_autoscaler_is_in_charge" in reasons


async def test_operator_override_ends_by_itself(db, store, capacity):
    await mode(db, "active", manual=5, manual_until="now() + interval '1 minute'")
    world = World(store)
    await world.run(2)
    assert world.asked == [5]
    await db.execute("UPDATE kavach.services SET manual_until = now() - interval '1 second'")
    assert (await world.run(1)).reasons[-1] != "manual_override"


async def test_blind_controller_changes_nothing(db, store, capacity):
    await mode(db, "active")
    world = World(store)
    await world.run(3)
    world.broken = True
    with pytest.raises(httpx.ConnectError):
        await world.run(1, load=500)
    await world.loop.stale(world.now + timedelta(seconds=20))
    last = await db.fetchrow("SELECT * FROM kavach.decisions ORDER BY id DESC LIMIT 1")
    assert (last["action"], last["reasons"]) == ("reject", ["measurements_too_old"])
    assert world.asked == []


async def test_budget_is_shared(db, store, capacity):
    await mode(db, "active")
    budget = Budget(1.0, {"other": 0.5})
    world = World(store, budget=budget)
    await world.run(3, load=500)
    assert world.asked == [2] and budget.used["pay"] == 0.5


class Fixed:
    """Predicts that demand will change by this many recent means."""

    def __init__(self, change):
        self.change = change

    def predict_many(self, rows):
        return [self.change] * len(rows)


async def champion(store, **changes):
    values = {
        "service": "pay",
        "kind": "forecast",
        "algorithm": "xgboost",
        "schema_version": features.SCHEMA,
        "horizon": 3,
        "state": "shadow",
        "trained_from": T0,
        "trained_to": T0,
        "windows": 1,
        "metrics": {},
        "settings": {},
        "file": b"x",
    }
    model = await store.add_model(**{**values, **changes})
    await store.promote(model)
    return model


async def test_forecast_scales_before_demand_arrives_and_is_checked(db, store, capacity):
    await mode(db, "active", headroom=0.1)
    model = await champion(store)
    world = World(store, load_model=lambda *_: Fixed(2.0))
    await world.run(36, load=15)
    assert world.asked == []
    await world.run(1)  # three minutes of history are complete
    assert world.asked == [3]  # 15 -> 45 expected, at 18 per pod
    await world.run(3)
    checked = await db.fetchrow("SELECT * FROM kavach.forecasts WHERE actual IS NOT NULL")
    assert (checked["predicted"], checked["actual"], checked["model_id"]) == (45, 15, model)
    assert checked["due_at"] - checked["made_at"] == timedelta(seconds=15)


async def test_a_bad_model_is_distrusted_and_then_withdrawn(db, store, capacity):
    model = await champion(store)
    world = World(store, load_model=lambda *_: Fixed(2.0))
    await world.run(37 + 70, load=15)
    last = await db.fetchrow("SELECT * FROM kavach.decisions ORDER BY id DESC LIMIT 1")
    assert "no_trusted_forecast" in last["reasons"]
    await world.run(70)
    assert (
        await db.fetchval("SELECT state FROM kavach.models WHERE id = $1", model) == "rolled_back"
    )
    assert await db.fetchval("SELECT action FROM kavach.events") == "model_rolled_back"


async def test_other_feature_schemas_and_changed_files_are_refused(db, store, capacity):
    await champion(store, schema_version=features.SCHEMA + 1)
    world = World(store, load_model=lambda *_: Fixed(2.0))
    await world.run(40)
    assert await db.fetchval("SELECT count(*) FROM kavach.forecasts") == 0
    await db.execute("UPDATE kavach.models SET file = 'changed'")
    with pytest.raises(ValueError, match="checksum"):
        await store.champion("pay", "forecast")


async def test_restart_remembers(db, store, capacity):
    world = World(store)
    await world.run(20, load=12)
    again = World(store)
    await again.loop.start()
    assert len(again.loop.history) == 19 and again.loop.normal.mean == pytest.approx(12)


async def test_the_application_role_cannot_rewrite_history(store):
    import asyncpg

    for forbidden in (
        "DELETE FROM kavach.windows",
        "UPDATE kavach.windows SET load = 1",
        "UPDATE kavach.decisions SET replicas = 1",
        "UPDATE kavach.models SET file = 'x'",
        "DELETE FROM kavach.events",
        "CREATE TABLE kavach.extra (a int)",
    ):
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await store.pool.execute(forbidden)


# Reading pods


class FakePod:
    def __init__(self):
        self.id, self.rows, self.arrivals, self.up = "a", [], {}, True

    def add(self, *durations_ms, status="ok"):
        for d in durations_ms:
            self.rows.append([len(self.rows) + 1, 0, int(d * 1000), "GET /x", 200, status])
            self.arrivals["GET /x"] = self.arrivals.get("GET /x", 0) + 1

    def answer(self, request):
        if not self.up:
            raise httpx.ConnectError("down")
        after = int(request.url.params["after"])
        found = [r for r in self.rows if r[0] > after]
        page = found[:3]
        fields = ["number", "finished_ms", "duration_us", "endpoint", "status", "outcome"]
        return httpx.Response(
            200,
            json={
                "started_id": self.id,
                "arrivals": self.arrivals,
                "cpu_ms": 10 * len(self.rows),
                "lost": 0,
                "last": page[-1][0] if page else after,
                "more": len(found) > 3,
                "fields": fields,
                "observations": page,
            },
        )


async def test_every_request_of_a_pod_is_counted_once():
    pod = FakePod()
    async with httpx.AsyncClient(transport=httpx.MockTransport(pod.answer)) as http:
        telemetry = PodTelemetry(http, "http://prometheus", "ns")
        place = (Pod("pay-1", "10.0.0.9", True, T0, T0),)

        async def read():
            readings, unread = await telemetry.read("pay", place)
            r = readings[0] if readings else None
            return (
                (r.durations_ms, r.endpoints, r.lost, unread) if r else (None, None, None, unread)
            )

        await telemetry.read("pay", ())  # reading began before the pod started
        pod.add(1, 2, 3, 4, 5)  # two pages
        assert await read() == ([1, 2, 3, 4, 5], {"GET /x": 5}, 0, 0)
        assert await read() == ([], {}, 0, 0)
        pod.add(6, status="failed")
        pod.up = False
        assert await read() == (None, None, None, 1)
        pod.up = True
        assert await read() == ([6], {"GET /x": 1}, 1, 0)  # two windows in one: not complete
        pod.id, pod.rows, pod.arrivals = "b", [], {}  # the process restarted
        pod.add(7, 8)
        assert await read() == ([7, 8], {"GET /x": 2}, 0, 0)
        await telemetry.read("pay", ())
        assert telemetry._seen == {}


async def test_the_past_of_a_pod_that_ran_before_reading_began_is_not_demand():
    # On 22 Dec the controller restarted while a payments pod was serving. Its first read failed,
    # and the next counted all 108,451 requests the pod had ever served as one window's.
    old, later = FakePod(), FakePod()
    pods = {"10.0.0.9": old, "10.0.0.8": later}
    transport = httpx.MockTransport(lambda request: pods[request.url.host].answer(request))
    async with httpx.AsyncClient(transport=transport) as http:
        telemetry = PodTelemetry(http, "http://prometheus", "ns")
        first = Pod("pay-1", "10.0.0.9", True, T0, T0)
        second = Pod("pay-2", "10.0.0.8", True, T0, T0)

        async def read(*place):
            readings, unread = await telemetry.read("pay", place)
            return {r.pod: (r.durations_ms, r.endpoints, r.lost) for r in readings}, unread

        old.add(*range(1, 11))  # served before the controller started
        old.up = False
        assert await read(first) == ({}, 1)
        old.up = True
        # Now we know where it stands, but not what it served in this window: incomplete.
        assert await read(first) == ({"pay-1": ([], {}, 1)}, 0)
        old.add(11, 12)
        later.add(5, 6, 7)  # a pod that started after us: everything it served counts
        assert await read(first, second) == (
            {"pay-1": ([11, 12], {"GET /x": 2}, 0), "pay-2": ([5, 6, 7], {"GET /x": 3}, 0)},
            0,
        )
        await read()
        assert telemetry._seen == {} and telemetry._older == set()


def test_reading_kubernetes_answers():
    assert cores("250m") == 0.25 and cores("2") == 2
    item = {
        "metadata": {"name": "pay-1", "creationTimestamp": "2026-12-15T09:00:00Z"},
        "status": {
            "podIP": "10.0.0.1",
            "conditions": [
                {"type": "Ready", "status": "True", "lastTransitionTime": "2026-12-15T09:00:06Z"}
            ],
        },
    }
    pod = read_pod(item)
    assert pod.ready and (pod.ready_at - pod.created_at).total_seconds() == 6 and not pod.leaving
    item["status"]["conditions"][0]["status"] = "False"
    item["metadata"]["deletionTimestamp"] = "2026-12-15T09:10:00Z"
    assert replace(read_pod(item), leaving=False).ready is False and read_pod(item).leaving
