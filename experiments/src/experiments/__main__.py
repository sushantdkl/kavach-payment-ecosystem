"""python -m experiments COMMAND

smoke        a few minutes of everything, to see that it works
costs        processor time of every kind of request
capacity     safe capacity of one pod of each service
start        how long a pod needs to become ready, without and with customers
agreement    our percentiles against those of Prometheus, for the same requests
collect      runs for training, in blocks that hold every family once; goes on until stopped
compare      static pods, HPA and Kavach on the same plans, in random order

Settings are read from the environment: DATABASE_URL, DISK, and for each command see below.
"""

import asyncio
import contextlib
import logging
import os
import random
import signal
import sys
from pathlib import Path

from kavach_ai.infrastructure import logs
from kavach_ai.infrastructure.persistence.store import connect

from . import capacity, checks
from .people import People, load_password
from .runner import SERVICES, Lab
from .workloads import FAMILIES, make

log = logging.getLogger("experiments")
LARGEST = int(os.environ.get("LARGEST", "8"))
# The highest average rate in a plan is about six times the normal rate.
PEAK = 6.0


async def normal_rate(lab: Lab, service: str, share: float) -> float:
    """So that the largest plan needs `share` of what LARGEST pods can serve safely."""
    per_pod = await lab.pool.fetchval(
        "SELECT per_pod FROM kavach.capacities WHERE service = $1 ORDER BY id DESC LIMIT 1", service
    )
    if per_pod is None:
        raise SystemExit(f"measure the capacity of {service} first")
    return share * per_pod * LARGEST / PEAK


async def smoke(lab: Lab) -> None:
    for service in SERVICES:
        await lab.strategy(service, "static-1", LARGEST)
        await lab.settle(service, 1)
    plans = {s: (make("steady", 1, 60), 5.0) for s in SERVICES}
    number = len(await lab.done("smoke-")) + 1
    result = await lab.run(f"smoke-{number}", "capacity", "static-1", plans)
    for service, found in result["result"].items():
        log.info("%s %s", service, found)


async def costs(lab: Lab) -> None:
    await capacity.costs(lab, "backend-auth", {"login": 8, "logout": 6, "other": 30})
    await capacity.costs(lab, "backend-payments", {"pay": 6, "other": 25})


async def measure(lab: Lab) -> None:
    for service in os.environ.get("ONLY", ",".join(SERVICES)).split(","):
        key = service.upper().replace("-", "_")
        steps = [float(s) for s in os.environ[f"STEPS_{key}"].split(",")]
        await capacity.one_pod(lab, service, steps, float(os.environ[f"OBJECTIVE_{key}"]))


async def collect(lab: Lab) -> None:
    """Both services at once, with different families, because customers do not take turns."""
    seconds, blocks = int(os.environ.get("SECONDS", "600")), int(os.environ.get("BLOCKS", "1000"))
    rates = {s: await normal_rate(lab, s, float(os.environ.get("SHARE", "0.6"))) for s in SERVICES}
    strategy = os.environ.get("STRATEGY", "hpa-300")
    for service in SERVICES:
        await lab.strategy(service, strategy, LARGEST)
    done = await lab.done("collect-")
    for block in range(1, blocks + 1):
        order = random.Random(f"block-{block}").sample(FAMILIES, len(FAMILIES))
        for family in order:
            name = f"collect-{block:03d}-{family}"
            if name in done:
                continue
            plans = {
                s: (make(family, 1000 * block + i, seconds), rates[s])
                for i, s in enumerate(SERVICES)
            }
            # The marks of attack-like parts must fit both services, so they share one seed.
            if plans[SERVICES[0]][0].abnormal:
                plans = {s: (make(family, 1000 * block, seconds), rates[s]) for s in SERVICES}
            await lab.run(name, "collection", strategy, plans)


async def compare(lab: Lab) -> None:
    service = os.environ.get("ONLY", "backend-auth")
    strategies = os.environ["STRATEGIES"].split(",")
    families = os.environ.get("FAMILIES", "spike,flash_crowd,ramp,recurring,attack_credentials")
    seconds, blocks = int(os.environ.get("SECONDS", "600")), int(os.environ.get("BLOCKS", "5"))
    label = os.environ.get("LABEL", "compare")
    rate = await normal_rate(lab, service, float(os.environ.get("SHARE", "0.75")))
    done = await lab.done(f"{label}-")
    for block in range(1, blocks + 1):
        for family in families.split(","):
            # All strategies of a block meet exactly the same customers.
            plan = make(family, 900_000 + block, seconds)
            for strategy in random.Random(f"{block}-{family}").sample(strategies, len(strategies)):
                name = f"{label}-{service}-{block:02d}-{family}-{strategy}"
                if name in done:
                    continue
                kind, _, value = strategy.partition("-")
                await lab.strategy(service, "static-1", LARGEST)
                start = int(value) if kind == "static" else 1
                await lab.cluster.scale(service, start)
                await lab.settle(service, start)
                await lab.strategy(service, strategy, LARGEST)
                # Three quiet minutes give the model the history that it needs.
                await asyncio.sleep(int(os.environ.get("QUIET", "190")))
                await lab.run(
                    name, "comparison", strategy, {service: (plan, rate)}, {"block": block}
                )


COMMANDS = {
    "smoke": smoke,
    "costs": costs,
    "capacity": measure,
    "start": checks.pod_start,
    "agreement": checks.agreement,
    "collect": collect,
    "compare": compare,
}


async def run(commands: list[str]) -> None:
    # Kubernetes asks before it stops a pod. The run in progress is then closed as interrupted.
    if sys.platform != "win32":
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, asyncio.current_task().cancel)
    disk = Path(os.environ.get("DISK", "/data"))
    people = People(load_password(disk), signers=1500, payers=200, shops=10)
    pool = await connect(os.environ["DATABASE_URL"], "experiments")
    async with Lab.kubernetes() as http:
        lab = Lab(pool, http, people, disk)
        await lab.close_interrupted()
        log.info("preparing sandbox customers")
        await people.prepare(disk / f"people-{len(people.everyone)}-created")
        log.info("ready: %d sandbox customers", len(people.everyone))
        sessions = asyncio.create_task(people.keep_signed_in())
        try:
            for command in commands:
                await COMMANDS[command](lab)
        finally:
            sessions.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await sessions
    log.info("finished: %s", " ".join(commands))


if __name__ == "__main__":
    wanted = sys.argv[1:]
    if not wanted or set(wanted) - set(COMMANDS):
        sys.exit(__doc__)
    logs.configure("INFO")
    asyncio.run(run(wanted))
