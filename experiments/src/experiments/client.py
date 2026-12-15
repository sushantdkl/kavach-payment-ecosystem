"""Sends requests at planned moments, whether or not earlier ones were answered.

Latency counts from the planned moment, so waiting caused by a slow service is never hidden
(coordinated omission). Every request uses a new connection, because Kubernetes chooses a pod
for each connection and real customers arrive on connections of their own.
"""

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

import aiohttp
from kavach_ai.domain.statistics.percentiles import summarise

TIMEOUT = 10.0
Action = Callable[[aiohttp.ClientSession, random.Random], Awaitable[tuple[str, int]]]


@dataclass
class Record:
    planned: float  # seconds from the start of the run
    sent: float
    finished: float
    name: str
    status: int  # 0: no answer

    @property
    def latency_ms(self) -> float:
        return (self.finished - self.planned) * 1000


@dataclass
class Outcome:
    started_at: float
    seconds: float
    records: list[Record] = field(default_factory=list)
    unsent: int = 0

    def summary(self, objective_ms: float, window: int = 5) -> dict:
        """What customers saw. A window fails when its P95 or its error share is too high."""
        late = summarise([(r.sent - r.planned) * 1000 for r in self.records])
        answered = [r for r in self.records if 0 < r.status < 500]
        latency = summarise([r.latency_ms for r in self.records])
        windows: dict[int, list[Record]] = {}
        for r in self.records:
            windows.setdefault(int(r.planned // window), []).append(r)
        failed = 0
        for found in windows.values():
            errors = sum(not 0 < r.status < 500 for r in found) / len(found)
            p95 = summarise([r.latency_ms for r in found]).percentiles[95]
            failed += errors > 0.01 or p95 > objective_ms
        statuses: dict[str, int] = {}
        for r in self.records:
            statuses[str(r.status)] = statuses.get(str(r.status), 0) + 1
        return {
            "requests": len(self.records),
            "unsent": self.unsent,
            "answered_share": len(answered) / len(self.records) if self.records else None,
            "over_objective_share": sum(
                r.latency_ms > objective_ms or not 0 < r.status < 500 for r in self.records
            )
            / max(len(self.records), 1),
            "windows": len(windows),
            "windows_failed": failed,
            "average_ms": latency.average if latency else None,
            "max_ms": latency.maximum if latency else None,
            "p50_ms": latency.percentiles[50] if latency else None,
            "p95_ms": latency.percentiles[95] if latency else None,
            "p99_ms": latency.percentiles[99] if latency else None,
            "client_late_p99_ms": late.percentiles[99] if late else None,
            "statuses": statuses,
        }


async def send(
    moments: list[tuple[float, Action]], seconds: float, seed: int, most_open: int = 2000
) -> Outcome:
    """`moments` are (second, action), sorted by time."""
    timeout = aiohttp.ClientTimeout(total=TIMEOUT)
    connector = aiohttp.TCPConnector(limit=0, force_close=True, ttl_dns_cache=300)
    r = random.Random(seed)
    running: set[asyncio.Task] = set()
    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as http:
        outcome = Outcome(time.time(), seconds)
        start = time.perf_counter()

        async def one(planned: float, action: Action) -> None:
            sent = time.perf_counter() - start
            try:
                name, status = await action(http, r)
            except (aiohttp.ClientError, TimeoutError, OSError):
                name, status = getattr(action, "__name__", "request"), 0
            outcome.records.append(Record(planned, sent, time.perf_counter() - start, name, status))

        for planned, action in moments:
            wait = planned - (time.perf_counter() - start)
            if wait > 0:
                await asyncio.sleep(wait)
            if len(running) >= most_open:
                outcome.unsent += 1  # reported, never hidden
                continue
            task = asyncio.create_task(one(planned, action))
            running.add(task)
            task.add_done_callback(running.discard)
        rest = seconds - (time.perf_counter() - start)
        if rest > 0:
            await asyncio.sleep(rest)
        if running:
            await asyncio.wait(running, timeout=TIMEOUT + 1)
    outcome.records.sort(key=lambda each: each.planned)
    return outcome
