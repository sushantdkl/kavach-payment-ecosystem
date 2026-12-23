"""A short stop of Kubernetes must not end a campaign."""

import asyncio
import re
import time

import httpx
import pytest

from experiments import runner
from experiments.workloads import make


def failing(times: int, problem: Exception):
    calls = []

    async def call() -> str:
        calls.append(1)
        if len(calls) <= times:
            raise problem
        return "answer"

    return call, calls


def status(code: int) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", "http://cluster")
    return httpx.HTTPStatusError("", request=request, response=httpx.Response(code))


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(runner, "WAITS", (0, 0, 0))


@pytest.mark.parametrize("problem", [httpx.ReadTimeout(""), httpx.ConnectError(""), status(503)])
async def test_a_short_stop_is_waited_out(problem):
    call, calls = failing(3, problem)
    assert await runner.patiently(call) == "answer"
    assert len(calls) == 4


async def test_a_long_stop_is_reported():
    call, _ = failing(9, httpx.ReadTimeout(""))
    with pytest.raises(httpx.ReadTimeout):
        await runner.patiently(call)


async def test_a_refusal_is_not_repeated():
    call, calls = failing(9, status(403))
    with pytest.raises(httpx.HTTPStatusError):
        await runner.patiently(call)
    assert len(calls) == 1


def test_every_run_names_the_machine_it_was_measured_on(tmp_path):
    (tmp_path / "cpuinfo").write_text("processor\t: 0\nmodel name\t: Test CPU @ 2.10GHz\n")
    (tmp_path / "meminfo").write_text("MemTotal:       16310452 kB\nMemFree: 1 kB\n")
    found = runner.machine(tmp_path)
    assert found["processor"] == "Test CPU @ 2.10GHz"
    assert found["memory"] == "16310452 kB"
    assert found["logical_cpus"] and found["kernel"]


def test_an_unreadable_machine_is_said_so_and_does_not_stop_a_run(tmp_path):
    found = runner.machine(tmp_path / "missing")
    assert found["processor"] is None and found["memory"] is None


class Unreachable:
    async def get(self, *args, **kwargs):
        raise httpx.ConnectError("no cluster")


async def test_unreadable_containers_are_recorded_not_fatal(monkeypatch, tmp_path):
    (tmp_path / "token").write_text("token")
    monkeypatch.setattr(runner, "ACCOUNT", tmp_path)
    lab = runner.Lab.__new__(runner.Lab)
    lab.http = Unreachable()
    found = await lab.environment()
    assert set(found["containers"]) == set(runner.SERVICES)
    assert all("unavailable" in c for c in found["containers"].values())


class Database:
    """Hands out run number 7 and keeps every change of a run, with the time it was made."""

    def __init__(self):
        self.changes = []
        self.times = []

    async def fetchval(self, query, *args):
        return 7

    async def execute(self, query, *args):
        self.changes.append(args)
        self.times.append(time.monotonic())


async def test_a_stopped_run_does_not_use_up_an_attempt_and_keeps_its_last_requests(monkeypatch):
    sending = asyncio.Event()

    async def endless(*args):
        sending.set()
        await asyncio.sleep(3600)

    async def nowhere():
        return {}

    monkeypatch.setattr(runner, "send", endless)
    monkeypatch.setattr(runner, "LAST_WINDOW", 0.05)
    lab = runner.Lab.__new__(runner.Lab)
    lab.pool = Database()
    lab.environment = nowhere
    lab.schedule = lambda *args: []
    plans = {"backend-payments": (make("ramp", 1, 600), 1.0)}
    task = asyncio.create_task(lab.run("tune-x-01-ramp-hpa-300-2", "comparison", "hpa-300", plans))
    await sending.wait()
    stopped = time.monotonic()
    task.cancel()  # what Kubernetes asks for when the campaign is stopped
    with pytest.raises(asyncio.CancelledError):
        await task
    [(run, valid, reason, _, name)] = lab.pool.changes
    assert (run, valid, reason) == (7, False, "interrupted")
    assert name == "tune-x-01-ramp-hpa-300-2-interrupted-7"
    # attempts() counts only names that end in the attempt number.
    assert not re.fullmatch(r"tune-x-01-ramp-hpa-300-[0-9]+", name)
    # The window that holds the last requests ended while the run was still open.
    assert lab.pool.times[0] - stopped >= 0.05


async def test_a_stopped_pause_stays_open_for_the_last_window(monkeypatch):
    monkeypatch.setattr(runner, "LAST_WINDOW", 0.05)
    lab = runner.Lab.__new__(runner.Lab)
    lab.pool = Database()
    with pytest.raises(asyncio.CancelledError):
        async with lab.hold("session"):
            stopped = time.monotonic()
            raise asyncio.CancelledError
    assert lab.pool.times[0] - stopped >= 0.05
