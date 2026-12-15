"""Trains challengers, tests them on newer data and promotes one only if it earns it."""

import math
import time
from collections.abc import Callable, Sequence
from datetime import timedelta
from typing import Any, Protocol

from ...domain import features, unusual
from ...domain.policies import learning
from ...domain.statistics import accuracy
from ...domain.statistics.descriptive import mean
from ...domain.statistics.percentiles import nearest_rank
from ...domain.statistics.series import ewma
from ..dataset import Example, examples, missing_families, split
from ..ports import Model

FEWEST_EXAMPLES = 200
ONE_AN_HOUR = 100 * (1 - features.STEP_SECONDS / 3600)  # percentile for one false flag per hour

SIMPLE: dict[str, Callable[[Example], float]] = {
    "last_value": lambda e: e.now,
    "moving_average": lambda e: mean(e.recent),
    "ewma": lambda e: ewma(e.recent, 0.5),
}


class Fitted(Protocol):
    def predict_many(self, rows: list[list[float]]) -> list[float]: ...
    def dump(self) -> bytes: ...


class Learning(Protocol):
    """Random Forest, XGBoost and Isolation Forest live behind this port."""

    choices: dict[str, list[dict[str, Any]]]  # algorithm -> settings worth trying

    def fit(self, algorithm: str, options: dict, rows: list, targets: list) -> Fitted: ...
    def load(self, algorithm: str, file: bytes) -> Fitted: ...
    def fit_detector(self, rows: list) -> Fitted: ...
    def versions(self) -> dict[str, str]: ...


class Store(Protocol):
    async def training_windows(self, service: str) -> list[dict[str, Any]]: ...
    async def champion(self, service: str, kind: str) -> Model | None: ...
    async def add_model(self, **values: Any) -> int: ...
    async def promote(self, model: int) -> None: ...


class NotEnough(Exception):
    """Training is not possible yet. The message says why."""


def score(found: Sequence[Example], predicted: Sequence[float]) -> learning.Score:
    families: dict[str, list[float]] = {}
    for e, p in zip(found, predicted, strict=True):
        families.setdefault(e.family, []).append(abs(e.actual - p))
    rising = [(e.actual, p) for e, p in zip(found, predicted, strict=True) if e.rising]
    return learning.Score(
        mae=accuracy.mae([e.actual for e in found], predicted),
        shortfall_rising=accuracy.shortfall(*zip(*rising, strict=True)) if rising else 0.0,
        by_family={name: mean(errors) for name, errors in families.items()},
    )


def report(found: Sequence[Example], predicted: Sequence[float]) -> dict[str, Any]:
    actual, s = [e.actual for e in found], score(found, predicted)
    return {
        "mae": s.mae,
        "rmse": accuracy.rmse(actual, predicted),
        "smape": accuracy.smape(actual, predicted),
        "shortfall_rising": s.shortfall_rising,
        "by_family": dict(s.by_family),
    }


def forecasts(model: Fitted, found: Sequence[Example]) -> list[float]:
    raw = model.predict_many([e.row for e in found])
    return [max(e.now + p * e.scale, 0.0) for e, p in zip(found, raw, strict=True)]


def compare_algorithms(learn: Learning, parts: dict[str, list[Example]]) -> dict[str, Any]:
    """Every algorithm, its settings chosen on `validate`, its errors reported on `test`."""
    train, validate, test = parts["train"], parts["validate"], parts["test"]
    results: dict[str, Any] = {
        name: {
            "validate": report(validate, [rule(e) for e in validate]),
            "test": report(test, [rule(e) for e in test]),
        }
        for name, rule in SIMPLE.items()
    }
    rows, targets = [e.row for e in train], [e.target for e in train]
    for algorithm, choices in learn.choices.items():
        tried = []
        started = time.perf_counter()
        for options in choices:
            model = learn.fit(algorithm, options, rows, targets)
            tried.append((score(validate, forecasts(model, validate)).mae, len(tried), model))
        _, index, best = min(tried, key=lambda t: t[:2])
        results[algorithm] = {
            "model": best,
            "options": choices[index],
            "tried": [{**o, "mae": t[0]} for o, t in zip(choices, tried, strict=True)],
            "seconds": round(time.perf_counter() - started, 2),
            "validate": report(validate, forecasts(best, validate)),
            "test": report(test, forecasts(best, test)),
        }
    return results


def usable(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Unusual windows of ordinary operation are held back. In a planned run they are the plan."""
    return [r for r in records if r["run"] or not r["unusual"]]


async def train_forecast(store: Store, learn: Learning, service: str, horizon: int) -> dict:
    parts = split(usable(await store.training_windows(service)))
    missing = missing_families(parts)
    made = {name: examples(records, horizon) for name, records in parts.items()}
    counts = {name: len(found) for name, found in made.items()}
    if min(counts.values(), default=0) < FEWEST_EXAMPLES:
        raise NotEnough(f"examples: {counts}, at least {FEWEST_EXAMPLES} are needed in each part")

    results = compare_algorithms(learn, made)
    winner = min(learn.choices, key=lambda name: results[name]["validate"]["mae"])
    chosen: Fitted = results[winner]["model"]
    old = await store.champion(service, "forecast")
    test = made["test"]
    rival_name = min(SIMPLE, key=lambda name: results[name]["validate"]["mae"])
    against: list[str] = []
    rivals = {rival_name: [SIMPLE[rival_name](e) for e in test]}
    if old and old.schema_version == features.SCHEMA and old.horizon == horizon:
        unseen = [e for e in test if e.at > old.trained_to]
        if len(unseen) < FEWEST_EXAMPLES:
            against.append("too_few_windows_newer_than_the_champion")
        else:
            before = learn.load(old.algorithm, old.file)
            rivals = {rival_name: [SIMPLE[rival_name](e) for e in unseen]}
            rivals[f"model_{old.id}"] = forecasts(before, unseen)
            test = unseen
    new_score = score(test, forecasts(chosen, test))
    for rival, predicted in rivals.items():
        _, reasons = learning.may_replace(new_score, score(test, predicted))
        against += [f"{rival}: {reason}" for reason in reasons]
    against += [f"{part}_lacks_{f}" for part, names in missing.items() for f in names]

    metrics = {
        name: {k: v for k, v in found.items() if k != "model"} for name, found in results.items()
    }
    model = await store.add_model(
        service=service,
        kind="forecast",
        algorithm=winner,
        schema_version=features.SCHEMA,
        horizon=horizon,
        state="rejected" if against else "shadow",
        trained_from=made["train"][0].at,
        trained_to=made["validate"][-1].at + timedelta(seconds=horizon * features.STEP_SECONDS),
        windows=counts["train"],
        metrics={"examples": counts, "algorithms": metrics, "against": against},
        settings={
            "options": results[winner]["options"],
            "features": list(features.NAMES),
            "versions": learn.versions(),
            "promised_mae": results[winner]["test"]["mae"],
        },
        file=chosen.dump(),
    )
    if not against:
        await store.promote(model)
    return {"model": model, "algorithm": winner, "promoted": not against, "against": against}


# Unusual workloads


def detection(flags: Sequence[bool], labels: Sequence[bool]) -> dict[str, float]:
    hits = sum(f and y for f, y in zip(flags, labels, strict=True))
    false = sum(f and not y for f, y in zip(flags, labels, strict=True))
    normal = labels.count(False) if isinstance(labels, list) else sum(not y for y in labels)
    hours = normal * features.STEP_SECONDS / 3600
    flagged, real = hits + false, sum(labels)
    precision = hits / flagged if flagged else 0.0
    recall = hits / real if real else 0.0
    both = precision + recall
    return {
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / both if both else 0.0,
        "false_per_hour": false / hours if hours else 0.0,
        "windows": len(labels),
        "abnormal": real,
    }


async def train_detector(store: Store, learn: Learning, service: str) -> dict:
    """Learns from normal windows only. Labels written in the plan of a run are used to choose and
    to judge, never to learn."""
    parts = split(await store.training_windows(service))
    normal = [r["window"] for r in parts["train"] if not r["abnormal"]]
    usual = unusual.usual_mix(normal)
    made: dict[str, tuple[list, list]] = {}
    for name, records in parts.items():
        rows, labels = [], []
        for i in range(unusual.NEEDED, len(records) + 1):
            row = unusual.build([r["window"] for r in records[i - unusual.NEEDED : i]], usual)
            if row is not None:
                rows.append(row)
                labels.append(records[i - 1]["abnormal"])
        made[name] = rows, labels
    learned = [row for row, bad in zip(*made["train"], strict=True) if not bad]
    calm = [row for row, bad in zip(*made["validate"], strict=True) if not bad]
    if min(len(learned), len(calm)) < FEWEST_EXAMPLES:
        raise NotEnough(f"normal windows: {len(learned)} to learn from, {len(calm)} to choose with")

    forest, simple = learn.fit_detector(learned), unusual.RobustDistance.learn(learned)
    scorers: dict[str, Callable[[list], list[float]]] = {
        "isolation_forest": forest.predict_many,
        "robust_distance": lambda rows: [simple.score(r) for r in rows],
    }
    results = {}
    for name, scorer in scorers.items():
        threshold = nearest_rank(sorted(scorer(calm)), ONE_AN_HOUR)
        results[name] = {
            "threshold": threshold,
            **{
                part: detection([s > threshold for s in scorer(rows)], labels)
                for part, (rows, labels) in made.items()
                if part != "train" and rows
            },
        }
    judged = any(made["validate"][1])
    winner = "robust_distance"
    if results["isolation_forest"]["validate"]["f1"] > results[winner]["validate"]["f1"]:
        winner = "isolation_forest"
    against = [] if judged else ["no_planned_unusual_workload_to_judge_with"]
    if judged and results[winner]["validate"]["recall"] < 0.5:
        against.append("finds_less_than_half")
    model = await store.add_model(
        service=service,
        kind="anomaly",
        algorithm=winner,
        schema_version=unusual.SCHEMA,
        horizon=0,
        state="rejected" if against else "shadow",
        trained_from=parts["train"][0]["window"].ended_at,
        trained_to=parts["validate"][-1]["window"].ended_at,
        windows=len(learned),
        metrics={"algorithms": results, "against": against},
        settings={
            "threshold": results[winner]["threshold"],
            "usual_mix": usual,
            "features": list(unusual.NAMES),
            "centres": simple.centres,
            "spreads": simple.spreads,
            "versions": learn.versions(),
        },
        file=forest.dump() if winner == "isolation_forest" else b"{}",
    )
    if not against:
        await store.promote(model)
    return {"model": model, "algorithm": winner, "promoted": not against, "against": against}


def finite(value: Any) -> Any:
    """JSON has no infinity or not-a-number."""
    if isinstance(value, dict):
        return {k: finite(v) for k, v in value.items()}
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value
