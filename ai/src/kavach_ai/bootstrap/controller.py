"""ai-controller: measures every five seconds, decides, and scales when the mode is ACTIVE."""

import asyncio
import logging
import ssl
import time
from datetime import UTC, datetime

import httpx

from ..application.use_cases.control import Budget, Controller
from ..domain.features import STEP_SECONDS
from ..infrastructure.forecasting.learners import Learners
from ..infrastructure.health import Heartbeat, serve
from ..infrastructure.kubernetes.client import ACCOUNT, KubernetesCluster
from ..infrastructure.persistence.store import Store, connect
from ..infrastructure.telemetry.pods import PodTelemetry
from .config import Settings

log = logging.getLogger("kavach_ai.controller")
ONLY_ONE = 0x4B41_0001  # advisory lock: two controllers must never act at once


async def run(settings: Settings) -> None:
    heart = Heartbeat(60)
    pool = await connect(settings.database_url.get_secret_value(), "ai-controller")
    lock = await pool.acquire()
    while not await lock.fetchval("SELECT pg_try_advisory_lock($1)", ONLY_ONE):
        heart.beat()
        log.info("waiting for the other controller to stop")
        await asyncio.sleep(2)
    store, budget = Store(pool), Budget(settings.budget_cores)
    learners = Learners()
    trust = ssl.create_default_context(cafile=str(ACCOUNT / "ca.crt"))
    async with (
        httpx.AsyncClient(base_url=settings.kubernetes_url, verify=trust) as kubernetes,
        httpx.AsyncClient() as http,
    ):
        cluster = KubernetesCluster(kubernetes, settings.namespace)
        telemetry = PodTelemetry(http, settings.prometheus_url, settings.namespace)
        controllers = []
        for name in settings.names:
            await store.add_service(name)
            controller = Controller(name, store, cluster, telemetry, learners.load, budget)
            await controller.start()
            controllers.append(controller)
        serve(9000, heart, lambda: {c.service: c.status for c in controllers})
        log.info("controller started", extra={"fields": {"services": settings.names}})

        due = time.monotonic()
        while True:
            # If the database connection is lost, so is the lock. Failing here restarts the pod.
            await lock.fetchval("SELECT 1")
            await asyncio.gather(*(_round(c) for c in controllers))
            heart.beat()
            due = max(due + STEP_SECONDS, time.monotonic())
            await asyncio.sleep(due - time.monotonic())


async def _round(controller: Controller) -> None:
    try:
        await controller.tick(datetime.now(UTC), time.monotonic())
    except Exception:
        log.exception("round failed", extra={"fields": {"service": controller.service}})
        try:
            await controller.stale(datetime.now(UTC))
        except Exception:
            log.exception("could not record the failure")
