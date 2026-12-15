"""Measurements of the system itself: how long a pod needs to start, and whether our own latency
numbers agree with those of Prometheus."""

import asyncio
import json
import logging
import time
from datetime import UTC, datetime

import httpx
from kavach_ai.domain.statistics.descriptive import mean
from kavach_ai.domain.statistics.percentiles import combine, summarise
from kavach_ai.infrastructure.telemetry.pods import PodTelemetry

from .client import send
from .runner import NAMESPACE, SERVICES, Lab
from .workloads import Plan

log = logging.getLogger("experiments")
PROMETHEUS = "http://prometheus:9090"


def keep(lab: Lab, name: str, found: dict) -> None:
    """Saved beside the raw results, with the time, so an older check is never overwritten."""
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = lab.disk / "checks" / f"{name}-{stamp}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(found, indent=1, default=str))
    log.info("saved %s", path)


async def _start_one(lab: Lab, service: str, pods: int) -> float:
    """Seconds from asking for one more pod until it is ready to serve."""
    began = time.monotonic()
    await lab.cluster.scale(service, pods + 1)
    while len((await lab.cluster.workload(service)).ready) < pods + 1:
        if time.monotonic() - began > 180:
            raise RuntimeError(f"{service}: a pod did not become ready in 180 s")
        await asyncio.sleep(0.2)
    took = time.monotonic() - began
    await lab.cluster.scale(service, pods)
    await lab.settle(service, pods)
    return took


async def pod_start(lab: Lab, repeats: int = 10) -> None:
    """Once without customers and once while the existing pod is busy: a busy computer is slower."""
    found: dict[str, dict] = {}
    for service in SERVICES:
        await lab.strategy(service, "static-1", 8)
        await lab.settle(service, 1)
        per_pod = await lab.pool.fetchval(
            "SELECT per_pod FROM kavach.capacities WHERE service = $1 ORDER BY id DESC LIMIT 1",
            service,
        )
        quiet = [await _start_one(lab, service, 1) for _ in range(repeats)]
        seconds = 45 * repeats
        plan = Plan("constant", 1, seconds, [1.0] * seconds)
        moments = lab.schedule(service, plan, per_pod, lab.mix(service))
        load = asyncio.create_task(send(moments, seconds, 1))
        try:
            await asyncio.sleep(5)
            busy = [await _start_one(lab, service, 1) for _ in range(repeats)]
        finally:
            load.cancel()
            await asyncio.gather(load, return_exceptions=True)
        found[service] = {"quiet": quiet, "busy": busy}
        for name, times in found[service].items():
            s = summarise(times)
            log.info(
                "%s %s: median %.1f s, slowest %.1f s", service, name, s.percentiles[50], s.maximum
            )
    keep(lab, "pod-start", found)


async def agreement(lab: Lab, seconds: int = 180, pods: int = 3) -> None:
    """The same requests, seen by us, by Prometheus and through an average of pods."""
    results = {}
    async with httpx.AsyncClient() as http:
        for service in SERVICES:
            await lab.strategy(service, f"static-{pods}", 8)
            await lab.settle(service, pods)
            per_pod = await lab.pool.fetchval(
                "SELECT per_pod FROM kavach.capacities WHERE service = $1 ORDER BY id DESC LIMIT 1",
                service,
            )
            ours = PodTelemetry(http, PROMETHEUS, NAMESPACE)
            await ours.read(service, (await lab.cluster.workload(service)).ready)
            await asyncio.sleep(20)  # Prometheus needs readings from before the first request
            plan = Plan("constant", 2, seconds, [1.0] * seconds)
            moments = lab.schedule(service, plan, 0.6 * pods * per_pod, lab.mix(service))
            load = asyncio.create_task(send(moments, seconds, 2))
            durations: dict[str, list[float]] = {}
            while not load.done():
                await asyncio.sleep(5)
                readings, _ = await ours.read(service, (await lab.cluster.workload(service)).ready)
                for r in readings:
                    durations.setdefault(r.pod, []).extend(r.durations_ms)
            await asyncio.sleep(15)
            readings, _ = await ours.read(service, (await lab.cluster.workload(service)).ready)
            for r in readings:
                durations.setdefault(r.pod, []).extend(r.durations_ms)
            whole = summarise(combine(durations.values()))
            alone = [summarise(d) for d in durations.values()]
            span = f"{seconds + 40}s"
            bucket = (
                f'http_request_duration_seconds_bucket{{app="{service}",'
                f'route!~"/livez|/readyz"}}[{span}]'
            )
            results[service] = {
                "requests_ours": whole.count,
                "requests_prometheus": await ours.query(
                    f'sum(increase(http_request_duration_seconds_count{{app="{service}"}}[{span}]))'
                ),
                "percentiles": {
                    p: {
                        "ours_ms": whole.percentiles[p],
                        "prometheus_ms": 1000
                        * (
                            await ours.query(
                                f"histogram_quantile({p / 100}, sum by (le) (increase({bucket})))"
                            )
                            or 0
                        ),
                        "average_of_pods_ms": mean([s.percentiles[p] for s in alone]),
                    }
                    for p in (50, 95, 99)
                },
                "requests_per_pod": {pod: len(d) for pod, d in durations.items()},
            }
            log.info("%s %s", service, results[service])
    keep(lab, "agreement", results)
