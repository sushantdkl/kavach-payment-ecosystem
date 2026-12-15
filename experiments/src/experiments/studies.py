"""Questions answered from recorded telemetry, without new load. Comparison runs are never read.

forecasting   every method at every horizon, judged on the newest episodes
headroom      how many pods each headroom would have asked for, and how often that was too few
retraining    one model kept for ever against models trained again as data arrived
"""

import asyncio
import json
import logging
import os
from collections import deque
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kavach_ai.application.dataset import Example, episodes, examples, split
from kavach_ai.application.use_cases.train import (
    SIMPLE,
    compare_algorithms,
    forecasts,
    report,
    usable,
)
from kavach_ai.domain import features
from kavach_ai.domain.policies import headroom
from kavach_ai.domain.policies.capacity import replicas_for
from kavach_ai.domain.statistics.descriptive import mean
from kavach_ai.infrastructure.forecasting.learners import Learners
from kavach_ai.infrastructure.persistence.store import Store, connect

log = logging.getLogger("experiments")
HORIZONS = (1, 2, 3, 4, 6, 12)  # windows: 5, 10, 15, 20, 30 and 60 seconds
BLOCK = 9  # episodes: every family once


def plain(results: dict[str, Any]) -> dict[str, Any]:
    return {n: {k: v for k, v in r.items() if k != "model"} for n, r in results.items()}


def forecasting(records: list[dict], learn: Learners) -> dict[str, Any]:
    found = {}
    for horizon in HORIZONS:
        parts = {name: examples(part, horizon) for name, part in split(records).items()}
        found[horizon * features.STEP_SECONDS] = {
            "examples": {name: len(part) for name, part in parts.items()},
            "methods": plain(compare_algorithms(learn, parts)),
        }
        log.info("forecasting: %d s done", horizon * features.STEP_SECONDS)
    return found


def replay(
    found: Sequence[Example],
    predicted: Sequence[float],
    capacity: float,
    keep: float | None,
    horizon: int,
) -> dict[str, float]:
    """The formula alone, without limits on speed. `keep` None: adaptive.

    A plan is short when the demand that arrived needs more pods than were planned. How a forecast
    turned out is known only `horizon` windows later, so adaptive headroom learns it that late."""
    adaptive, errors, waiting = headroom.Adaptive(), [], deque()
    pods, short, missing, used = [], 0, 0.0, []
    for e, p in zip(found, predicted, strict=True):
        if len(waiting) == horizon:
            error, missed = waiting.popleft()
            errors.append(error)
            adaptive = adaptive.after(missed)
        h = adaptive.headroom(errors[-240:]) if keep is None else keep
        planned = max(replicas_for(max(e.now, p), capacity, h), 1)
        pods.append(planned)
        used.append(h)
        short += replicas_for(e.actual, capacity, 0) > planned
        missing += max(e.actual - planned * capacity, 0.0)
        waiting.append((headroom.shortfall(e.actual, p), e.actual > p / (1 - h)))
    return {
        "mean_pods": mean(pods),
        "short_share": short / len(found),
        "missing_per_window": missing / len(found),
        "mean_headroom": mean(used),
    }


def headrooms(records: list[dict], learn: Learners, capacity: float, horizon: int) -> dict:
    """Reactive (no forecast) and forecast plans with every headroom, on the test part."""
    parts = {name: examples(part, horizon) for name, part in split(records).items()}
    results = compare_algorithms(learn, parts)
    winner = min(learn.choices, key=lambda n: results[n]["validate"]["mae"])
    test = parts["test"]
    sources = {
        "reactive": [e.now for e in test],
        winner: forecasts(results[winner]["model"], test),
        "perfect_forecast": [e.actual for e in test],  # the best that any forecast could do
    }
    choices = {"0%": 0.0, "5%": 0.05, "10%": 0.1, "20%": 0.2, "adaptive": None}
    return {
        source: {
            name: replay(test, predicted, capacity, keep, horizon) for name, keep in choices.items()
        }
        for source, predicted in sources.items()
    }


def retraining(records: list[dict], learn: Learners, horizon: int) -> list[dict[str, Any]]:
    """Walks through time: block n is always forecast by models that saw only earlier blocks."""
    groups = episodes(records)
    blocks = [groups[i : i + BLOCK] for i in range(0, len(groups) - BLOCK + 1, BLOCK)]
    made = [examples([r for g in block for r in g], horizon) for block in blocks]
    options = {"rounds": 150, "max_depth": 3, "learning_rate": 0.05}

    def fit(seen: list[list[Example]]):
        every = [e for part in seen for e in part]
        return learn.fit("xgboost", options, [e.row for e in every], [e.target for e in every])

    first = fit(made[:2]) if len(made) > 2 else None
    steps = []
    for i in range(2, len(made)):
        test = made[i]
        steps.append(
            {
                "block": i + 1,
                "from": test[0].at,
                "trained_once": report(test, forecasts(first, test)),
                "trained_again": report(test, forecasts(fit(made[:i]), test)),
                "last_value": report(test, [SIMPLE["last_value"](e) for e in test]),
            }
        )
    return steps


async def study(service: str, horizon: int) -> dict[str, Any]:
    pool = await connect(os.environ["DATABASE_URL"], "studies", size=1)
    try:
        records = usable(await Store(pool).training_windows(service))
        records = [r for r in records if r["run"]]  # ordinary operation is nearly silent here
        capacity = await pool.fetchval(
            "SELECT per_pod FROM kavach.capacities WHERE service = $1 ORDER BY id DESC LIMIT 1",
            service,
        )
    finally:
        await pool.close()
    learn = Learners(int(os.environ.get("THREADS", "2")))
    return {
        "service": service,
        "made_at": datetime.now(UTC),
        "windows": len(records),
        "runs": len({r["run"] for r in records}),
        "horizon_seconds": horizon * features.STEP_SECONDS,
        "capacity": capacity,
        "versions": learn.versions(),
        "forecasting": forecasting(records, learn),
        "headroom": headrooms(records, learn, capacity, horizon),
        "retraining": retraining(records, learn, horizon),
    }


def save(found: dict[str, Any], folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"study-{found['service']}-{found['made_at']:%Y%m%dT%H%M%SZ}.json"
    path.write_text(json.dumps(found, indent=1, default=str), encoding="utf-8")
    return path


async def main(services: Sequence[str], folder: Path) -> None:
    for service in services:
        log.info(
            "saved %s", save(await study(service, int(os.environ.get("HORIZON", "4"))), folder)
        )


if __name__ == "__main__":
    logging.basicConfig(level="INFO")
    asyncio.run(main(("backend-auth", "backend-payments"), Path(os.environ.get("DISK", "data"))))
