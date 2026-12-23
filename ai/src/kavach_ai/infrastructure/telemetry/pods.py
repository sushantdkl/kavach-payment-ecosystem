"""Reads raw request observations from every pod, and processor use from Prometheus."""

import asyncio
import logging
import math

import httpx

from ...application.ports import Pod, PodReading, Resources
from ...domain.statistics.descriptive import counter_increase

log = logging.getLogger("kavach_ai.telemetry")


class PodTelemetry:
    """Remembers where it stopped reading each pod, so every request is counted exactly once."""

    def __init__(self, http: httpx.AsyncClient, prometheus_url: str, namespace: str) -> None:
        self._http, self._prometheus, self._namespace = http, prometheus_url, namespace
        self._seen: dict[str, dict] = {}  # pod name -> last position
        self._missed: set[str] = set()  # pods that did not answer last time
        # Pods that were running before we first read their service. Their counters hold their
        # past, not the current window, until we know where they stand. A pod started later is
        # new: everything it has served counts.
        self._older: set[str] = set()
        self._started: set[str] = set()  # services read at least once

    async def read(self, service: str, pods: tuple[Pod, ...]) -> tuple[list[PodReading], int]:
        if service not in self._started:
            self._started.add(service)
            self._older |= {p.name for p in pods}
        asked = [p for p in pods if p.address and (p.ready or p.name in self._seen)]
        answers = await asyncio.gather(*(self._one(p) for p in asked), return_exceptions=True)
        readings = []
        unread = 0
        for pod, answer in zip(asked, answers, strict=True):
            if isinstance(answer, PodReading):
                readings.append(answer)
            elif isinstance(answer, Exception):
                unread += pod.ready and not pod.leaving
                self._missed.add(pod.name)
                log.warning(
                    "pod not read", extra={"fields": {"pod": pod.name, "error": repr(answer)}}
                )
        names = {p.name for p in pods}
        for name in [n for n in self._seen if n.startswith(f"{service}-") and n not in names]:
            del self._seen[name]
        self._older -= {n for n in self._older if n.startswith(f"{service}-") and n not in names}
        return readings, unread

    async def _one(self, pod: Pod) -> PodReading:
        before = self._seen.get(pod.name)
        missed = pod.name in self._missed
        durations: list[float] = []
        refused = failed = lost = 0
        after = before["last"] if before else 0
        while True:
            reply = await self._http.get(
                f"http://{pod.address}:9000/observations?after={after}", timeout=2
            )
            reply.raise_for_status()
            body = reply.json()
            if before and body["started_id"] != before["id"]:
                # The process restarted: its counters began again at 0.
                before, after = {"id": body["started_id"], "arrivals": {}, "cpu_ms": 0}, 0
                continue
            column = {name: i for i, name in enumerate(body["fields"])}
            for row in body["observations"]:
                durations.append(row[column["duration_us"]] / 1000)
                outcome = row[column["outcome"]]
                refused += outcome == "refused"
                failed += outcome == "failed"
            lost += body["lost"]
            after = body["last"]
            if not body["more"]:
                break
        self._missed.discard(pod.name)
        earlier = before["arrivals"] if before else {}
        self._seen[pod.name] = {
            "id": body["started_id"],
            "last": after,
            "arrivals": body["arrivals"],
            "cpu_ms": body["cpu_ms"],
        }
        if before is None and pod.name in self._older:
            # First contact with a pod that ran before us: now we know where it stands. Its share
            # of this window is unknown, so the window is marked incomplete instead of being
            # given hours of past requests (once 108,451 of them, read as 20,000 per second).
            self._older.discard(pod.name)
            return PodReading(pod.name, {}, [], 0, 0, 0, lost=1)
        return PodReading(
            pod=pod.name,
            endpoints={
                name: grown
                for name, total in body["arrivals"].items()
                if (grown := counter_increase(earlier.get(name, 0), total, restarted=False))
            },
            durations_ms=durations,
            refused=refused,
            failed=failed,
            # What a new pod used to start is not the cost of serving customers.
            cpu_ms=body["cpu_ms"] - before["cpu_ms"] if before else 0,
            # After a missed reading the counts cover two windows, so this one is not complete.
            lost=lost + missed,
        )

    async def resources(self, service: str) -> Resources:
        pods = f'namespace="{self._namespace}",pod=~"{service}-.*"'
        box = f'{pods},container="{service}"'
        cfs = "container_cpu_cfs"
        queries = (
            f"sum(increase({cfs}_throttled_periods_total{{{box}}}[30s]))"
            f" / sum(increase({cfs}_periods_total{{{box}}}[30s]))",
            f"sum(container_memory_working_set_bytes{{{box}}})",
            f"1000 * sum(rate(db_wait_seconds_sum{{{pods}}}[20s]))"
            f" / sum(rate(db_wait_seconds_count{{{pods}}}[20s]))",
        )
        return Resources(*await asyncio.gather(*(self.query(q) for q in queries)))

    async def query(self, query: str) -> float | None:
        try:
            reply = await self._http.get(
                f"{self._prometheus}/api/v1/query", params={"query": query}, timeout=2
            )
            found = reply.raise_for_status().json()["data"]["result"]
            value = float(found[0]["value"][1]) if found else math.nan
        except (httpx.HTTPError, KeyError, ValueError):
            return None  # the decision works without it
        return value if math.isfinite(value) else None
