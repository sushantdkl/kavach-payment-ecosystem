"""Measures what requests cost and how much one pod can serve, before any model is used."""

import asyncio
import logging

from kavach_ai.domain.policies.capacity import Level, Objective, highest_safe, safe_capacity
from kavach_ai.domain.statistics.percentiles import summarise

from .people import MIXES
from .runner import Lab
from .workloads import Plan

log = logging.getLogger("experiments")
WARM_UP = 20  # seconds of every step that are not judged
BUSY = 0.8  # share of the processor limit above which requests queue and their cost is not exact


def constant(level: float, seconds: int) -> Plan:
    return Plan("constant", 1, seconds, [level] * seconds)


# What each action calls, measured in this order. Some use up what an earlier one makes (nobody can
# sign out without signing in). It is made before the run; the known cost of any other is taken off.
STOCKED = {"logout", "look", "pay"}
ENDPOINTS = {
    "backend-auth": {
        "login": "POST /v1/auth/login",
        "validate": "GET /v1/auth/validate",
        "renew": "POST /v1/auth/refresh",
        "logout": "POST /v1/auth/logout",
    },
    "backend-payments": {
        "wallet": "GET /v1/wallet",
        "history": "GET /v1/transactions",
        "transfer": "POST /v1/transfers",
        "ask": "POST /v1/merchant/payments",
        "look": "GET /v1/payments/{reference}",
        "pay": "POST /v1/payments/{reference}/pay",
    },
}


async def costs(lab: Lab, service: str, rates: dict[str, float], seconds: int = 60) -> None:
    """Processor time per request of each endpoint, above what an idle pod uses.

    One kind of request at a time, at a low rate. The weight is its cost divided by the average cost
    of the usual mix, so the usual mix has a weight of 1 per request."""
    await lab.strategy(service, "static-1", 8)
    await lab.settle(service, 1)
    await asyncio.sleep(30)  # nobody is served: this is what an idle pod uses
    found: dict[str, float] = {}
    for action, endpoint in ENDPOINTS[service].items():
        rate = rates.get(action, rates["other"])
        counts, used, time = await _alone(lab, service, action, rate, seconds)
        known = sum(found.get(name, 0.0) * n for name, n in counts.items() if name != endpoint)
        idle = await _idle(lab, service) * time * 1000
        share = used / 1000 / time / (await lab.cluster.workload(service)).cpu_limit
        if share > BUSY:
            raise RuntimeError(f"{action}: the pod used {share:.0%} of its limit, lower the rate")
        if counts.get(endpoint, 0) < 100:
            raise RuntimeError(f"{action}: only {counts.get(endpoint, 0)} requests were measured")
        found[endpoint] = max((used - idle - known) / counts[endpoint], 0.05)
        log.info("%s costs %.2f ms of processor time %s", endpoint, found[endpoint], counts)
    shares = {ENDPOINTS[service][action]: share for action, share in MIXES[service].items()}
    standard = sum(found[name] * share for name, share in shares.items()) / sum(shares.values())
    for name, cost in found.items():
        await lab.pool.execute(
            """INSERT INTO kavach.weights (service, endpoint, cpu_ms, weight)
               VALUES ($1, $2, $3, $4) ON CONFLICT (service, endpoint) DO UPDATE SET
                   cpu_ms = excluded.cpu_ms, weight = excluded.weight, measured_at = now()""",
            service,
            name,
            cost,
            cost / standard,
        )


async def _alone(
    lab: Lab, service: str, action: str, rate: float, seconds: int
) -> tuple[dict[str, int], float, float]:
    """Requests per endpoint, processor milliseconds and seconds of one run with one action."""
    name = f"cost-{service}-{action}"
    for _ in range(4):
        if action in STOCKED:
            await lab.people.stock(action, min(round(1.2 * rate * seconds), 500))
            await asyncio.sleep(10)  # so that their windows are not part of the run
        run = await lab.run(
            f"{name}-{await _next(lab, name)}",
            "capacity",
            "static-1",
            {service: (constant(1.0, seconds), rate)},
            mixes={service: {action: 1}},
        )
        if run["valid"]:
            break
    else:
        raise RuntimeError(f"{name}: no valid run")
    rows = await lab.pool.fetch(
        """SELECT cpu, seconds, endpoints FROM kavach.windows w
           JOIN kavach.runs r ON r.id = w.run_id
           WHERE r.id = $1 AND service = $2 AND cpu IS NOT NULL
             AND ended_at > r.started_at + interval '10 seconds'""",
        run["id"],
        service,
    )
    counts: dict[str, int] = {}
    for row in rows:
        for endpoint, count in row["endpoints"].items():
            counts[endpoint] = counts.get(endpoint, 0) + count
    return (
        counts,
        sum(r["cpu"] * r["seconds"] for r in rows) * 1000,
        sum(r["seconds"] for r in rows),
    )


async def _idle(lab: Lab, service: str) -> float:
    """Cores that one pod uses without customers: health checks, metrics and our own readings.
    Only recent windows count, because the computer may have run at another speed before."""
    found = await lab.pool.fetchval(
        """SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY cpu / ready) FROM kavach.windows
           WHERE service = $1 AND arrivals = 0 AND ready > 0 AND cpu IS NOT NULL
             AND ended_at > now() - interval '30 minutes'""",
        service,
    )
    return found or 0.0


async def _next(lab: Lab, prefix: str) -> int:
    return 1 + await lab.pool.fetchval(
        "SELECT count(*) FROM kavach.runs WHERE name LIKE $1", prefix + "-%"
    )


async def one_pod(
    lab: Lab, service: str, steps: list[float], objective_ms: float, repeats: int = 3
) -> float:
    """Raises the rate step by step on a single pod, several times, and stores the result."""
    await lab.strategy(service, "static-1", 8)
    await lab.settle(service, 1)
    objective = Objective(objective_ms)
    await lab.pool.execute(
        "UPDATE kavach.services SET objective_ms = $2 WHERE name = $1", service, objective_ms
    )
    best, measured = [], []
    for repeat in range(repeats):
        levels: list[Level] = []
        for rate in steps:
            for _ in range(4):  # a run that our own client spoiled says nothing about the pod
                number = await _next(lab, f"capacity-{service}")
                run = await lab.run(
                    f"capacity-{service}-{number}",
                    "capacity",
                    "static-1",
                    {service: (constant(1.0, 60 + WARM_UP), rate)},
                    {"repeat": repeat, "offered": rate},
                )
                if run["valid"]:
                    break
                await lab.settle(service, 1)
            else:
                raise RuntimeError(f"{service}: no valid run at {rate} requests per second")
            level = await _level(lab, run, service, rate)
            levels.append(level)
            log.info("%s: %s keeps=%s", service, level, objective.holds(level))
            if not objective.holds(level):
                break  # a higher rate would only overload it more
            await lab.settle(service, 1)
        best.append(highest_safe(levels, objective))
        measured.append([level.__dict__ for level in levels])
    capacity = safe_capacity(best)
    cores = (await lab.cluster.workload(service)).cpu_limit
    await lab.pool.execute(
        """INSERT INTO kavach.capacities (service, per_pod, cpu_limit, objective_ms, detail)
           VALUES ($1, $2, $3, $4, $5)""",
        service,
        capacity,
        cores,
        objective_ms,
        {"highest_safe": best, "levels": measured, "steps": steps},
    )
    log.info("%s: %s per repeat, plan with %.1f per pod", service, best, capacity)
    return capacity


async def _level(lab: Lab, run: dict, service: str, offered: float) -> Level:
    """From the customers' side, because a queue in front of the pod is invisible inside it."""
    records = run["records"][service]
    judged = [r for r in records if r.planned >= WARM_UP]
    seconds = run["seconds"] - WARM_UP
    answered = [r for r in judged if 0 < r.status < 500]
    latency = summarise([r.latency_ms for r in judged])
    in_time = sum(r.finished <= run["seconds"] + 1 for r in answered)
    return Level(
        offered=len(judged) / seconds,
        answered=in_time / seconds,
        p95_ms=latency.percentiles[95] if latency else 0.0,
        error_share=1 - len(answered) / len(judged) if judged else 1.0,
    )
