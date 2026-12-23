"""python -m experiments COMMAND

smoke        a few minutes of everything, to see that it works
soak         both services under changing load for long, to see that the computer keeps up
costs        processor time of every kind of request
capacity     safe capacity of one pod of each service
start        how long a pod needs to become ready, without and with customers
agreement    our percentiles against those of Prometheus, for the same requests
collect      runs for training, in blocks that hold every family once
study        forecasting, headroom and retraining compared on the collected telemetry
tune         finds the best target for the HPA, on plans that are not used again
compare      static pods, the tuned HPA and Kavach on the same plans, in random order
components   Kavach with every kind of headroom, on two of those plans
demo         Kavach in ACTIVE mode on one service for one plan: a check that it really scales

Settings are read from the environment: DATABASE_URL, DISK, and for each command see below.
"""

import asyncio
import contextlib
import logging
import os
import random
import signal
import sys
import traceback
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from kavach_ai.infrastructure import logs
from kavach_ai.infrastructure.persistence.store import connect

from . import capacity, checks, protocol, studies
from .people import People, load_secrets
from .runner import SERVICES, Lab
from .workloads import FAMILIES, make

log = logging.getLogger("experiments")
LARGEST = protocol.LARGEST


async def per_pod(lab: Lab, service: str) -> float:
    found = await lab.pool.fetchval(
        "SELECT per_pod FROM kavach.capacities WHERE service = $1 ORDER BY id DESC LIMIT 1", service
    )
    if found is None:
        raise SystemExit(f"measure the capacity of {service} first")
    return found


async def normal_rate(lab: Lab, service: str, share: float) -> float:
    """So that the largest plan needs `share` of what LARGEST pods can serve safely."""
    return share * await per_pod(lab, service) * LARGEST / protocol.PEAK


async def smoke(lab: Lab) -> None:
    for service in SERVICES:
        await lab.strategy(service, "static-1", LARGEST)
        await lab.settle(service, 1)
    plans = {s: (make("steady", 1, 60), 5.0) for s in SERVICES}
    number = len(await lab.done("smoke-")) + 1
    result = await lab.run(f"smoke-{number}", "capacity", "static-1", plans)
    for service, found in result["result"].items():
        log.info("%s %s", service, found)


async def soak(lab: Lab) -> None:
    """The kind of load that `collect` makes, but never used as training data."""
    plan = make("oscillating", 1, int(os.environ.get("SECONDS", "600")))
    share = float(os.environ.get("SHARE", "0.6"))
    for service in SERVICES:
        await lab.strategy(service, "hpa-300", LARGEST)
    plans = {s: (plan, await normal_rate(lab, s, share)) for s in SERVICES}
    number = len(await lab.done("soak-")) + 1
    result = await lab.run(f"soak-{number}", "capacity", "hpa-300", plans)
    for service, found in result["result"].items():
        log.info("%s %s", service, found)


async def costs(lab: Lab) -> None:
    # Passwords and PINs are hashed, so these actions need low rates to stay below saturation.
    auth = {"login": 3, "logout": 6, "other": 30}
    payments = {"pay": 3, "transfer": 3, "ask": 15, "other": 25}
    async with lab.hold("costs"):
        await capacity.costs(lab, "backend-auth", auth)
        await capacity.costs(lab, "backend-payments", payments)


async def measure(lab: Lab) -> None:
    async with lab.hold("capacity"):
        for service in services():
            key = service.upper().replace("-", "_")
            steps = [float(s) for s in os.environ[f"STEPS_{key}"].split(",")]
            objective = float(os.environ[f"OBJECTIVE_{key}"])
            await capacity.one_pod(lab, service, steps, objective)


async def start(lab: Lab) -> None:
    async with lab.hold("start"):
        await checks.pod_start(lab)


async def agreement(lab: Lab) -> None:
    async with lab.hold("agreement"):
        await checks.agreement(lab)


async def collect(lab: Lab) -> None:
    """Both services at once, with different families, because customers do not take turns. An
    invalid run is repeated twice at most; every attempt stays recorded."""
    seconds, blocks = int(os.environ.get("SECONDS", "600")), int(os.environ.get("BLOCKS", "12"))
    rates = {s: await normal_rate(lab, s, float(os.environ.get("SHARE", "0.6"))) for s in SERVICES}
    strategy = os.environ.get("STRATEGY", "hpa-300")
    for service in SERVICES:
        await lab.strategy(service, strategy, LARGEST)
    async with lab.hold("collect"):  # training waits, and idle minutes between runs are not data
        for block in range(1, blocks + 1):
            order = random.Random(f"block-{block}").sample(FAMILIES, len(FAMILIES))
            for family in order:
                name = f"collect-{block:03d}-{family}"
                plans = {
                    s: (make(family, 1000 * block + i, seconds), rates[s])
                    for i, s in enumerate(SERVICES)
                }
                # The marks of attack-like parts must fit both services, so they share one seed.
                if plans[SERVICES[0]][0].abnormal:
                    plans = {s: (make(family, 1000 * block, seconds), rates[s]) for s in SERVICES}
                before = await lab.attempts(name)
                for attempt in range(len(before) + 1, 4):
                    if any(before.values()):
                        break
                    if (await lab.run(f"{name}-{attempt}", "collection", strategy, plans))["valid"]:
                        break


async def one_by_one(
    lab: Lab, label: str, service: str, strategies: list[str], families: Sequence[str],
    blocks: int, seed: int,
) -> None:  # fmt: skip
    """All strategies of a block meet exactly the same customers, in random order. An invalid run
    is repeated twice at most; every attempt stays recorded."""
    rate = await normal_rate(lab, service, protocol.SHARE)
    for block in range(1, blocks + 1):
        for family in families:
            plan = make(family, seed + block, protocol.SECONDS)
            for strategy in random.Random(f"{block}-{family}").sample(strategies, len(strategies)):
                name = f"{label}-{service}-{block:02d}-{family}-{strategy}"
                before = await lab.attempts(name)
                for attempt in range(len(before) + 1, 4):
                    if any(before.values()):
                        break
                    kind, _, value = strategy.partition("-")
                    start = int(value) if kind == "static" else 1
                    await lab.strategy(service, f"static-{start}", LARGEST)
                    await lab.settle(service, start)
                    await lab.strategy(service, strategy, LARGEST)
                    await asyncio.sleep(protocol.QUIET)
                    run = await lab.run(
                        f"{name}-{attempt}", "comparison", strategy, {service: (plan, rate)},
                        {"block": block, "stage": label},
                    )  # fmt: skip
                    if run["valid"]:
                        break


def services() -> list[str]:
    return os.environ.get("ONLY", ",".join(SERVICES)).split(",")


async def tune(lab: Lab) -> None:
    """The best target for the HPA of each service, so that Kavach does not beat a weak rival."""
    strategies = [f"hpa-{t}" for t in protocol.TUNING_TARGETS]
    for service in services():
        async with lab.hold("tune"):
            await one_by_one(
                lab, "tune", service, strategies, protocol.TUNING_FAMILIES, 1, protocol.TUNING_SEED
            )


async def rivals(lab: Lab, service: str) -> tuple[str, str]:
    rows = await lab.pool.fetch(
        """SELECT strategy, result->$1 AS r FROM kavach.runs
           WHERE valid AND name LIKE $2""",
        service,
        f"tune-{service}-%",
    )
    found = protocol.summarise_tuning(
        (
            int(r["strategy"].removeprefix("hpa-")),
            r["r"]["windows_failed"] / r["r"]["windows"],
            r["r"]["pod_seconds"],
        )
        for r in rows
    )
    if {t.target for t in found} != set(protocol.TUNING_TARGETS):
        raise SystemExit(f"tune the HPA of {service} first")
    best = protocol.best_target(found)
    capacity_now = await per_pod(lab, service)
    rate = await normal_rate(lab, service, protocol.SHARE)
    static = protocol.static_pods(protocol.tuning_plans(), rate, capacity_now)
    log.info("%s: hpa-%d from %s, static-%d", service, best.target, found, static)
    return f"static-{static}", f"hpa-{best.target}"


async def compare(lab: Lab) -> None:
    for service in services():
        strategies = [*await rivals(lab, service), "kavach-full"]
        async with lab.hold("compare"):
            await one_by_one(
                lab, "compare", service, strategies,
                protocol.FAMILIES, protocol.BLOCKS, protocol.FINAL_SEED,
            )  # fmt: skip


async def components(lab: Lab) -> None:
    """The parts of Kavach on the same plans as `compare`, whose kavach-full runs complete them."""
    async with lab.hold("components"):
        await one_by_one(
            lab, "components", "backend-auth", list(protocol.COMPONENTS),
            protocol.COMPONENT_FAMILIES, protocol.BLOCKS, protocol.FINAL_SEED,
        )  # fmt: skip


DEMO_SEED = 700_001  # used by no other command, so no tuned or judged plan is seen early


async def demo(lab: Lab) -> None:
    """Kavach in charge of one service for one plan, to see that it really creates pods and that
    they become ready. A check, not a comparison: no `stage`, no protocol seed, never training
    data, and no setting of Kavach is changed because of it. Then AFTER owns the pods again."""
    service = os.environ.get("ONLY", "backend-payments")
    plan = make(os.environ.get("FAMILY", "flash_crowd"), DEMO_SEED, protocol.SECONDS)
    rate = await normal_rate(lab, service, protocol.SHARE)
    async with lab.hold("demo"):
        await lab.strategy(service, "static-1", LARGEST)
        await lab.settle(service, 1)
        try:
            await lab.strategy(service, "kavach-full", LARGEST)
            await asyncio.sleep(protocol.QUIET)
            number = len(await lab.done("demo-")) + 1
            found = await lab.run(
                f"demo-{number}", "capacity", "kavach-full", {service: (plan, rate)}
            )
        finally:
            await lab.strategy(service, os.environ.get("AFTER", "hpa-300"), LARGEST)
    log.info("%s %s", service, found["result"].get(service))


async def study(lab: Lab) -> None:
    """No load: only calculations on what `collect` recorded."""
    for service in SERVICES:
        found = await studies.study(service, int(os.environ.get("HORIZON", "4")))
        log.info("saved %s", studies.save(found, lab.disk / "studies"))


COMMANDS = {
    "smoke": smoke,
    "soak": soak,
    "costs": costs,
    "capacity": measure,
    "start": start,
    "agreement": agreement,
    "collect": collect,
    "study": study,
    "tune": tune,
    "compare": compare,
    "components": components,
    "demo": demo,
}


async def run(commands: list[str]) -> None:
    # Kubernetes asks before it stops a pod. The run in progress is then closed as interrupted.
    if sys.platform != "win32":
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, asyncio.current_task().cancel)
    disk = Path(os.environ.get("DISK", "/data"))
    people = People(*load_secrets(disk), signers=1500, payers=200, shops=10)
    pool = await connect(os.environ["DATABASE_URL"], "experiments")
    async with Lab.kubernetes() as http:
        lab = Lab(pool, http, people, disk)
        await lab.close_interrupted()
        # Sign-ins, top-ups and renewals of this client outside a planned run are not customers.
        # Without this mark, 50 seconds of preparation were once stored as ordinary demand.
        async with lab.hold("session"):
            await session(lab, people, disk, commands)
    log.info("finished: %s", " ".join(commands))


async def session(lab: Lab, people: People, disk: Path, commands: list[str]) -> None:
    log.info("preparing sandbox customers")
    await people.prepare(disk / f"people-{len(people.everyone)}-created")
    log.info("ready: %d sandbox customers", len(people.everyone))
    sessions = asyncio.create_task(people.keep_signed_in())
    try:
        for command in commands:
            await COMMANDS[command](lab)
    except Exception:
        # Kubernetes keeps only the last log, so the reason is written to the disk too.
        folder = disk / "crashes"
        folder.mkdir(exist_ok=True)
        name = f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}.txt"
        (folder / name).write_text(traceback.format_exc())
        raise
    finally:
        sessions.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await sessions


if __name__ == "__main__":
    wanted = sys.argv[1:]
    if not wanted or set(wanted) - set(COMMANDS):
        sys.exit(__doc__)
    logs.configure("INFO")
    asyncio.run(run(wanted))
