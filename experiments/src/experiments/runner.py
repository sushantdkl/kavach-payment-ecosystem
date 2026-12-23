"""Carries out runs one after another and records each, also when it fails."""

import asyncio
import contextlib
import csv
import gzip
import hashlib
import json
import logging
import os
import platform
import random
import re
import ssl
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import asyncpg
import httpx
from kavach_ai.infrastructure.kubernetes.client import ACCOUNT, KubernetesCluster

from .client import Action, Outcome, send
from .people import ATTACKS, MIXES, People
from .workloads import Plan, arrivals

log = logging.getLogger("experiments")
SERVICES = ("backend-auth", "backend-payments")
NAMESPACE = "kavach-pay"
WAITS = (1, 2, 5, 10, 10, 10)  # seconds between attempts when Kubernetes does not answer
LATE_MS = 100  # when our own client is later than this, it was the bottleneck and the run is void
# Seconds until the controller has filed the window that holds the last requests. A window belongs
# to the run open when it ends, so a run or pause closes only after this.
LAST_WINDOW = 6


async def patiently[T](call: Callable[[], Awaitable[T]]) -> T:
    """A busy computer can stop Kubernetes for some seconds. That must not end a campaign of days.
    Only for calls that may safely be made twice."""
    for wait in WAITS:
        try:
            return await call()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code < 500:
                raise
            problem = exc
        except httpx.TransportError as exc:
            problem = exc
        log.warning("Kubernetes did not answer, trying again in %d s: %r", wait, problem)
        await asyncio.sleep(wait)
    return await call()


def machine(root: Path = Path("/proc")) -> dict[str, Any]:
    """The computer as this pod sees it. A kind node shares the kernel and processors of the host,
    so this names the machine whose capacity was measured. Turbo and power settings of Windows
    cannot be seen from here; docs/limitations.md records them."""

    def first(name: str, key: str) -> str | None:
        try:
            lines = (root / name).read_text().splitlines()
        except OSError:
            return None
        return next((line.split(":", 1)[1].strip() for line in lines if line.startswith(key)), None)

    return {
        "processor": first("cpuinfo", "model name"),
        "logical_cpus": os.cpu_count(),
        "memory": first("meminfo", "MemTotal"),
        "kernel": platform.release(),
    }


class PatientCluster(KubernetesCluster):
    async def _call(self, method: str, path: str, **options: Any) -> dict:
        ask = super()._call
        return await patiently(lambda: ask(method, path, **options))


class Lab:
    """The cluster, the database of Kavach, and the disk for raw results."""

    def __init__(self, pool: asyncpg.Pool, http: httpx.AsyncClient, people: People, disk: Path):
        self.pool, self.http, self.people, self.disk = pool, http, people, disk
        self.cluster = PatientCluster(http, NAMESPACE)

    @staticmethod
    def kubernetes() -> httpx.AsyncClient:
        trust = ssl.create_default_context(cafile=str(ACCOUNT / "ca.crt"))
        return httpx.AsyncClient(base_url="https://kubernetes.default.svc", verify=trust)

    async def _hpa(self, method: str, name: str = "", body: dict | None = None) -> int:
        path = f"/apis/autoscaling/v2/namespaces/{NAMESPACE}/horizontalpodautoscalers"
        headers = {"Authorization": f"Bearer {(ACCOUNT / 'token').read_text()}"}
        url = f"{path}/{name}" if name else path

        async def ask() -> httpx.Response:
            return await self.http.request(method, url, json=body, headers=headers, timeout=10)

        reply = await patiently(ask)
        # 409: an attempt without an answer had created it after all.
        if reply.status_code not in (200, 201, 404, 409):
            raise RuntimeError(f"HPA {method}: {reply.status_code} {reply.text[:300]}")
        return reply.status_code

    async def environment(self) -> dict[str, Any]:
        """Where a run was measured. Capacity holds only for one machine and one container size,
        so every manifest names both. Never fails a run: what cannot be read is said so."""
        containers: dict[str, Any] = {}
        for service in SERVICES:
            path = f"/apis/apps/v1/namespaces/{NAMESPACE}/deployments/{service}"
            try:
                headers = {"Authorization": f"Bearer {(ACCOUNT / 'token').read_text()}"}
                reply = await patiently(lambda p=path, h=headers: self.http.get(p, headers=h))
                box = reply.raise_for_status().json()["spec"]["template"]["spec"]["containers"][0]
                containers[service] = {"image": box["image"], "resources": box.get("resources")}
            except (OSError, httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
                containers[service] = {"unavailable": repr(exc)}
        return {"machine": machine(), "containers": containers}

    async def strategy(self, service: str, name: str, largest: int) -> None:
        """static-N | hpa-M (M millicores per pod) | kavach-0 | kavach-5 | kavach-10 |
        kavach-adaptive | kavach-full. Exactly one of them owns the number of pods."""
        kind, _, value = name.partition("-")
        await self._hpa("DELETE", service)
        mode, headroom, guard = "shadow", None, True
        if kind == "kavach":
            mode, guard = "active", value == "full"
            headroom = int(value) / 100 if value.isdecimal() else None
        async with self.pool.acquire() as conn, conn.transaction():
            await conn.execute(
                """UPDATE kavach.services SET mode = $2, headroom = $3, anomaly_guard = $4,
                       largest = $5, smallest = 1, manual = NULL, manual_until = NULL
                   WHERE name = $1""",
                service, mode, headroom, guard, largest,
            )  # fmt: skip
            await conn.execute(
                """INSERT INTO kavach.events (actor, action, service, detail)
                   VALUES ('experiment', 'strategy_changed', $1, $2)""",
                service,
                {"strategy": name},
            )
        if kind == "static":
            await self.cluster.scale(service, int(value))
        elif kind == "hpa":
            metric = {"type": "AverageValue", "averageValue": f"{value}m"}
            body = {
                "apiVersion": "autoscaling/v2",
                "kind": "HorizontalPodAutoscaler",
                "metadata": {"name": service},
                "spec": {
                    "scaleTargetRef": {
                        "apiVersion": "apps/v1",
                        "kind": "Deployment",
                        "name": service,
                    },
                    "minReplicas": 1,
                    "maxReplicas": largest,
                    "metrics": [
                        {"type": "Resource", "resource": {"name": "cpu", "target": metric}}
                    ],
                    # The default of 300 s would keep pods longer than Kavach does.
                    "behavior": {"scaleDown": {"stabilizationWindowSeconds": 60}},
                },
            }
            await self._hpa("POST", body=body)
        elif kind != "kavach":
            raise ValueError(f"unknown strategy: {name}")

    async def settle(self, service: str, pods: int, longest: float = 400) -> None:
        """Every run starts from the same number of ready pods."""
        until = time.monotonic() + longest
        calm = 0
        while time.monotonic() < until:
            now = await self.cluster.workload(service)
            right = now.wanted == pods == len(now.ready) and not now.starting
            calm = calm + 1 if right else 0
            if calm >= 3:
                return
            await asyncio.sleep(3)
        raise RuntimeError(f"{service} did not settle at {pods} pods")

    @staticmethod
    def mix(service: str) -> dict[str, int]:
        return MIXES[service]

    def schedule(
        self, service: str, plan: Plan, normal: float, mix: dict[str, int]
    ) -> list[tuple[float, Action]]:
        r = random.Random(f"{service}-{plan.family}-{plan.seed}")
        names, shares = zip(*mix.items(), strict=True)
        chosen = arrivals([level * normal for level in plan.levels], r)
        moments = [
            (at, getattr(self.people, name))
            for at, name in zip(chosen, r.choices(names, shares, k=len(chosen)), strict=True)
        ]
        if plan.abnormal:
            attack = getattr(self.people, ATTACKS[plan.family][service])
            extra = arrivals([level * normal for level in plan.abnormal_levels], r)
            moments += [(at, attack) for at in extra]
        return sorted(moments, key=lambda m: m[0])

    async def objective(self, service: str) -> float:
        return await self.pool.fetchval(
            "SELECT objective_ms FROM kavach.services WHERE name = $1", service
        )

    async def run(
        self,
        name: str,
        purpose: str,
        strategy: str,
        plans: dict[str, tuple[Plan, float]],  # service -> plan and its normal rate
        extra: dict[str, Any] | None = None,
        mixes: dict[str, dict[str, int]] | None = None,
    ) -> dict[str, Any]:
        """One recorded run. The plan is stored before the first request is sent."""
        first, _ = next(iter(plans.values()))
        mixes = {**MIXES, **(mixes or {})}
        manifest = {
            "origin": "controlled",
            "commit": os.environ.get("GIT_COMMIT", "unknown"),
            "environment": await self.environment(),
            "seconds": first.seconds,
            "abnormal": first.abnormal,
            "services": {
                s: {"seed": p.seed, "normal_rate": rate, "details": p.details, "mix": mixes[s]}
                for s, (p, rate) in plans.items()
            },
            **(extra or {}),
        }
        moments = {s: self.schedule(s, p, rate, mixes[s]) for s, (p, rate) in plans.items()}
        run = await self.pool.fetchval(
            """INSERT INTO kavach.runs (name, purpose, family, strategy, plan)
               VALUES ($1, $2, $3, $4, $5) RETURNING id""",
            name, purpose, first.family, strategy, manifest,
        )  # fmt: skip
        log.info("run started: %s", name)
        valid, reason, result = False, "interrupted", {}
        records: dict[str, list] = {}
        try:
            began = datetime.now(UTC)
            outcomes = await asyncio.gather(
                *(send(m, first.seconds, plans[s][0].seed) for s, m in moments.items())
            )
            await asyncio.sleep(LAST_WINDOW)
            for service, outcome in zip(moments, outcomes, strict=True):
                records[service] = outcome.records
                result[service] = {
                    **outcome.summary(await self.objective(service)),
                    **await self._cost(service, began),
                    "raw": self._save(name, service, outcome),
                }
            problems = self._problems(result, first.seconds)
            valid, reason = not problems, "; ".join(problems) or None
        except Exception as exc:
            reason = repr(exc)
            log.exception("run failed: %s", name)
        finally:
            # A stopped campaign ends its run here. As close_interrupted does after a restart, the
            # new name keeps the run out of attempts(), so stopping does not use up a repeat.
            # Its last requests stay in the run, not outside every run where they would count as
            # customers (two windows did on 23 December).
            stopped = reason == "interrupted"
            if stopped:
                await asyncio.sleep(LAST_WINDOW)
            await asyncio.shield(
                self.pool.execute(
                    """UPDATE kavach.runs SET finished_at = now(), valid = $2, reason = $3,
                           result = $4, name = $5 WHERE id = $1""",
                    run, valid, reason, result, f"{name}-interrupted-{run}" if stopped else name,
                )
            )  # fmt: skip
        log.info("run finished: %s valid=%s %s", name, valid, reason or "")
        return {
            "id": run,
            "valid": valid,
            "reason": reason,
            "result": result,
            "records": records,
            "seconds": first.seconds,
        }

    async def _cost(self, service: str, since: datetime) -> dict[str, Any]:
        """What the service used. Pods that were still starting are paid for too."""
        row = await self.pool.fetchrow(
            """SELECT count(*) AS measured, sum((ready + starting) * seconds) AS pod_seconds,
                   max(ready) AS most_pods, sum(cpu * seconds) AS cpu_seconds,
                   count(*) FILTER (WHERE lost > 0 OR unread > 0) AS incomplete
               FROM kavach.windows WHERE service = $1 AND ended_at > $2""",
            service,
            since,
        )
        changes = await self.pool.fetchval(
            "SELECT count(*) FROM kavach.scalings WHERE service = $1 AND seen_at > $2",
            service,
            since,
        )
        return {**dict(row), "scalings": changes}

    @staticmethod
    def _problems(result: dict[str, Any], seconds: int) -> list[str]:
        found = []
        for service, r in result.items():
            if r["unsent"]:
                found.append(f"{service}: client could not send {r['unsent']} requests")
            if (r["client_late_p99_ms"] or 0) > LATE_MS:
                found.append(f"{service}: client was late by {r['client_late_p99_ms']:.0f} ms")
            if r["measured"] < 0.95 * seconds / 5:
                found.append(f"{service}: only {r['measured']} windows measured")
        return found

    def _save(self, name: str, service: str, outcome: Outcome) -> dict[str, str]:
        """Every single request, never changed afterwards. The hash proves it."""
        path = self.disk / "raw" / f"{name}--{service}.csv.gz"
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", newline="", compresslevel=5) as file:
            writer = csv.writer(file)
            writer.writerow(("planned_s", "sent_s", "finished_s", "name", "status"))
            for r in outcome.records:
                writer.writerow(
                    (f"{r.planned:.4f}", f"{r.sent:.4f}", f"{r.finished:.4f}", r.name, r.status)
                )
        return {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

    async def attempts(self, name: str) -> dict[str, bool]:
        """Earlier attempts at one run, and whether each was valid. A restart does not count."""
        rows = await self.pool.fetch(
            """SELECT name, valid FROM kavach.runs WHERE name ~ $1 AND finished_at IS NOT NULL""",
            f"^{re.escape(name)}-[0-9]+$",
        )
        return {r["name"]: r["valid"] for r in rows}

    @contextlib.asynccontextmanager
    async def hold(self, label: str) -> AsyncIterator[None]:
        """Marks the whole time of a comparison or check. The trainer waits, so every run meets the
        same models, and nothing of this time becomes training data."""
        number = await self.pool.fetchval(
            """INSERT INTO kavach.runs (name, purpose, family, strategy, plan)
               VALUES ($1, 'comparison', 'pause', '-', '{}') RETURNING id""",
            f"{label}-pause-{datetime.now(UTC):%Y%m%dT%H%M%S}",
        )
        try:
            yield
        except (Exception, asyncio.CancelledError):
            # Stopped while it held: sign-ins of the preparation may still be in the open window.
            await asyncio.sleep(LAST_WINDOW)
            raise
        finally:
            await asyncio.shield(
                self.pool.execute(
                    """UPDATE kavach.runs SET finished_at = now(), valid = false,
                           reason = 'marks a time without training, not a run' WHERE id = $1""",
                    number,
                )
            )

    async def done(self, prefix: str) -> set[str]:
        """Finished runs, so a restarted campaign goes on where it stopped."""
        rows = await self.pool.fetch(
            "SELECT name FROM kavach.runs WHERE name LIKE $1 AND finished_at IS NOT NULL",
            prefix + "%",
        )
        return {r["name"] for r in rows}

    async def close_interrupted(self) -> None:
        await self.pool.execute(
            """UPDATE kavach.runs SET finished_at = now(), valid = false, reason = 'interrupted',
                   name = name || '-interrupted-' || id
               WHERE finished_at IS NULL"""
        )


def describe(plan: Plan) -> str:
    """The whole plan as text, for tests and for looking at it."""
    return json.dumps(asdict(plan), sort_keys=True)
