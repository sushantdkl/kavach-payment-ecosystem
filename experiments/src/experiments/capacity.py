"""Measures what requests cost and how much one pod can serve, before any model is used."""

import logging

from kavach_ai.domain.policies.capacity import Level, Objective, highest_safe, safe_capacity
from kavach_ai.domain.statistics.percentiles import summarise

from .people import MIXES
from .runner import Lab
from .workloads import Plan

log = logging.getLogger("experiments")
WARM_UP = 20  # seconds of every step that are not judged


def constant(level: float, seconds: int) -> Plan:
    return Plan("constant", 1, seconds, [level] * seconds)


async def costs(lab: Lab, service: str, rates: dict[str, float], seconds: int = 60) -> None:
    """Processor time per request of each endpoint, above what an idle pod uses.

    One kind of request at a time, at a low rate. The weight is its cost divided by the average cost
    of the usual mix, so the usual mix has a weight of 1 per request."""
    await lab.strategy(service, "static-1", 8)
    await lab.settle(service, 1)
    shares = MIXES[service]
    endpoints: dict[str, tuple[float, float]] = {}
    for action in shares:
        mix = {action: 1}
        rate = rates.get(action, rates["other"])
        result = await lab.run(
            f"cost-{service}-{action}-{await _next(lab, f'cost-{service}-{action}')}",
            "capacity",
            "static-1",
            {service: (constant(1.0, seconds), rate)},
            {"mix": mix},
            mixes={service: mix},
        )
        rows = await lab.pool.fetch(
            """SELECT cpu, seconds, endpoints FROM kavach.windows w
               JOIN kavach.runs r ON r.id = w.run_id
               WHERE r.id = $1 AND service = $2 AND cpu IS NOT NULL
                 AND ended_at > r.started_at + interval '10 seconds'""",
            result["id"],
            service,
        )
        counts: dict[str, int] = {}
        for row in rows:
            for name, count in row["endpoints"].items():
                counts[name] = counts.get(name, 0) + count
        main = max(counts, key=lambda n: counts[n])
        used = sum(r["cpu"] * r["seconds"] for r in rows) * 1000
        idle = await _idle(lab, service) * sum(r["seconds"] for r in rows) * 1000
        # Other endpoints appear only as a few renewals; their cost is within the rounding.
        cost = max((used - idle) / sum(counts.values()), 0.05)
        endpoints[main] = (cost, shares[action])
        log.info("%s costs %.2f ms of processor time", main, cost)
    total = sum(share for _, share in endpoints.values())
    standard = sum(cost * share for cost, share in endpoints.values()) / total
    for name, (cost, _) in endpoints.items():
        await lab.pool.execute(
            """INSERT INTO kavach.weights (service, endpoint, cpu_ms, weight)
               VALUES ($1, $2, $3, $4) ON CONFLICT (service, endpoint) DO UPDATE SET
                   cpu_ms = excluded.cpu_ms, weight = excluded.weight, measured_at = now()""",
            service,
            name,
            cost,
            cost / standard,
        )


async def _idle(lab: Lab, service: str) -> float:
    """Cores that one pod uses without customers: health checks, metrics and our own readings."""
    found = await lab.pool.fetchval(
        """SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY cpu / ready) FROM kavach.windows
           WHERE service = $1 AND arrivals = 0 AND ready > 0 AND cpu IS NOT NULL""",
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
            number = await _next(lab, f"capacity-{service}")
            run = await lab.run(
                f"capacity-{service}-{number}",
                "capacity",
                "static-1",
                {service: (constant(1.0, 60 + WARM_UP), rate)},
                {"repeat": repeat, "offered": rate},
            )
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
