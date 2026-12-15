"""Joins the measurements of all pods into one window for the service."""

from collections import Counter
from collections.abc import Sequence
from datetime import datetime

from ...domain.entities import Window, weigh
from ...domain.statistics.percentiles import combine, summarise
from ..ports import PodReading, Resources, Workload


def join(
    service: str,
    ended_at: datetime,
    seconds: float,
    workload: Workload,
    readings: Sequence[PodReading],
    unread: int,
    resources: Resources,
    weights: dict[str, float],
) -> Window:
    endpoints = Counter()
    for reading in readings:
        endpoints.update(reading.endpoints)
    return Window(
        service=service,
        ended_at=ended_at,
        seconds=seconds,
        arrivals=sum(endpoints.values()),
        completed=sum(len(r.durations_ms) for r in readings),
        refused=sum(r.refused for r in readings),
        failed=sum(r.failed for r in readings),
        load=weigh(endpoints, weights) / seconds,
        latency=summarise(combine(r.durations_ms for r in readings)),
        endpoints=dict(endpoints),
        ready=len(workload.ready),
        starting=len(workload.starting),
        wanted=workload.wanted,
        cpu=sum(r.cpu_ms for r in readings) / 1000 / seconds if readings else None,
        throttled=resources.throttled,
        memory=resources.memory,
        db_wait_ms=resources.db_wait_ms,
        lost=sum(r.lost for r in readings),
        unread=unread,
    )
