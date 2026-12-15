"""Splitting, training, promotion and the detector. The series are made up to check the code."""

import json
import math
import random
from datetime import UTC, datetime, timedelta

import pytest

from kavach_ai.application import dataset
from kavach_ai.application.use_cases import train
from kavach_ai.bootstrap import trainer
from kavach_ai.domain import unusual
from kavach_ai.domain.entities import Window
from kavach_ai.infrastructure.forecasting.learners import Learners

T0 = datetime(2026, 12, 1, tzinfo=UTC)
CHOICES = {
    "random_forest": [{"n_estimators": 20, "min_samples_leaf": 5}],
    "xgboost": [{"rounds": 60, "max_depth": 3, "learning_rate": 0.1}],
}


class Quick(Learners):
    choices = CHOICES


def wave(i, r):
    return 60 + 40 * math.sin(i / 9) + r.gauss(0, 1)


async def fill(store, runs=12, length=180, family=lambda n: "wave", make=wave, start=T0, bad=()):
    r = random.Random(4)
    for n in range(runs):
        begin = start + timedelta(hours=n)
        kind = family(n)
        plan = {"abnormal": [[300, 600]]} if kind in bad else {}
        run = await store.pool.fetchval(
            """INSERT INTO kavach.runs (name, purpose, family, strategy, plan, started_at,
                   finished_at, valid)
               VALUES ($1, 'collection', $2, 'static', $3, $4, $4, true) RETURNING id""",
            f"{start:%d}-{n}",
            kind,
            plan,
            begin,
        )
        for i in range(length):
            odd = bool(plan) and 60 <= i < 120
            load = max(make(i, r), 0)
            total = int(load * 5)
            refused = int(total * (0.5 if odd else r.uniform(0.01, 0.04)))
            mix = {"GET /a": total - total // 3, "GET /b": total // 3}
            if odd:
                mix = {"GET /a": total // 5, "GET /b": total - total // 5}
            at = begin + timedelta(seconds=5 * (i + 1))
            w = Window(
                "pay", at, 5, total, total, refused, 0, load, endpoints=mix, ready=1, wanted=1
            )
            await store.add_window(w, "steady", None, False, run)


def record(second, run=None, load=1.0, family="a"):
    at = T0 + timedelta(seconds=second)
    window = Window("pay", at, 5, 5, 5, 0, 0, load, ready=1)
    return {"window": window, "run": run, "family": family, "unusual": False, "abnormal": False}


def test_split_is_chronological_and_keeps_runs_whole():
    records = [record(3600 * run + 5 * i, run + 1) for run in range(20) for i in range(50)]
    parts = dataset.split(records)
    assert [len(parts[p]) for p in ("train", "validate", "test")] == [700, 150, 150]
    runs = {name: {r["run"] for r in found} for name, found in parts.items()}
    assert max(runs["train"]) < min(runs["validate"]) and max(runs["validate"]) < min(runs["test"])


def test_examples_never_cross_a_gap():
    records = [record(5 * i, load=i) for i in range(50)]
    records += [record(5 * i + 60, load=i) for i in range(50, 100)]  # a minute is missing
    made = dataset.examples(records, horizon=3)
    assert len(made) == 2 * (50 - 36 - 3 + 1)
    assert all(e.actual == e.now + 3 for e in made)


def test_missing_families_are_named():
    records = [record(3600 * n, n + 1, family="a" if n < 18 else "b") for n in range(20)]
    assert dataset.missing_families(dataset.split(records))["train"] == ["b"]


def test_models_survive_being_stored():
    r = random.Random(1)
    rows = [[r.random() for _ in range(4)] for _ in range(300)]
    targets = [a + b for a, b, *_ in rows]
    learn = Quick()
    for name, (options,) in CHOICES.items():
        model = learn.fit(name, options, rows, targets)
        again = learn.load(name, model.dump())
        assert again.predict_many(rows[:20]) == pytest.approx(model.predict_many(rows[:20]))
    forest = learn.fit_detector(rows)
    again = learn.load("isolation_forest", forest.dump())
    assert again.predict_many(rows[:9]) == pytest.approx(forest.predict_many(rows[:9]))


async def test_a_useful_model_is_promoted_and_kept_without_newer_data(db, store):
    await fill(store)
    first = await train.train_forecast(store, Quick(), "pay", 3)
    assert first["promoted"], first["against"]
    champion = await store.champion("pay", "forecast")
    algorithms = champion.metrics["algorithms"]
    assert set(algorithms) == {"last_value", "moving_average", "ewma", *CHOICES}
    best = algorithms[champion.algorithm]["test"]["mae"]
    assert best < 0.5 * algorithms["last_value"]["test"]["mae"]

    second = await train.train_forecast(store, Quick(), "pay", 3)  # without newer data
    assert not second["promoted"]
    assert second["against"] == [f"model_{champion.id}: not_3_percent_better"]
    assert await store.champion_id("pay", "forecast") == champion.id
    states = await db.fetch("SELECT state FROM kavach.models ORDER BY id")
    assert [s["state"] for s in states] == ["champion", "rejected"]


async def test_noise_cannot_be_predicted_and_nothing_is_promoted(db, store):
    """A random walk: the best forecast is the current value."""
    level = [60.0]

    def walk(i, r):
        level[0] = min(max(level[0] + r.gauss(0, 3), 5), 200)
        return level[0]

    await fill(store, make=walk)
    found = await train.train_forecast(store, Quick(), "pay", 1)
    assert not found["promoted"]


async def test_too_little_data_is_said_so(db, store):
    await fill(store, runs=2)
    with pytest.raises(train.NotEnough, match="at least 200"):
        await train.train_forecast(store, Quick(), "pay", 3)


async def test_comparison_and_invalid_runs_never_train(db, store):
    await fill(store, runs=3)
    assert len(await store.training_windows("pay")) == 540
    await db.execute("UPDATE kavach.runs SET valid = false WHERE name = '01-0'")
    await db.execute("UPDATE kavach.runs SET purpose = 'comparison' WHERE name = '01-1'")
    assert {r["run"] for r in await store.training_windows("pay")} == {
        await db.fetchval("SELECT id FROM kavach.runs WHERE name = '01-2'")
    }


async def test_detector_finds_planned_unusual_windows(db, store):
    await fill(store, family=lambda n: "mixed" if n % 2 else "calm", bad=("mixed",))
    found = await train.train_detector(store, Quick(), "pay")
    assert found["promoted"], found["against"]
    model = await store.champion("pay", "anomaly")
    judged = model.metrics["algorithms"][model.algorithm]["test"]
    assert judged["recall"] > 0.9 and judged["false_per_hour"] < 10


async def test_detector_is_not_used_unless_it_was_judged(db, store):
    await fill(store)
    found = await train.train_detector(store, Quick(), "pay")
    assert found["against"] == ["no_planned_unusual_workload_to_judge_with"]
    assert await store.champion_id("pay", "anomaly") is None


def test_mix_distance_and_robust_distance():
    assert unusual.mix_distance({"a": 5, "b": 5}, {"a": 0.5, "b": 0.5}) == 0
    assert unusual.mix_distance({"c": 5}, {"a": 0.5, "b": 0.5}) == 1
    assert unusual.mix_distance({"a": 10}, {"a": 0.5, "b": 0.5}) == 0.5
    simple = unusual.RobustDistance.learn([[v, 0] for v in (1, 2, 3, 4, 100)])
    assert simple.centres == [3, 0] and simple.spreads == [1.4826, 0.02]
    assert simple.score([3, 0.2]) == pytest.approx(10)


# When training starts


async def test_training_runs_by_itself_and_waits_for_measurements(db, store):
    await fill(store)
    await db.execute(
        """INSERT INTO kavach.runs (name, purpose, family, strategy, plan)
           VALUES ('compare', 'comparison', 'spike', 'hpa', '{}')"""
    )
    await trainer.check(store, Quick(), "pay", 3)
    assert await db.fetchval("SELECT count(*) FROM kavach.trainings") == 0
    await db.execute("UPDATE kavach.runs SET finished_at = now() WHERE name = 'compare'")
    await trainer.check(store, Quick(), "pay", 3)
    done = await db.fetchrow("SELECT * FROM kavach.trainings")
    assert (done["trigger"], done["outcome"]) == ("first_model", "promoted")
    assert json.loads(done["detail"])["forecast"]["algorithm"] in CHOICES
    await trainer.check(store, Quick(), "pay", 3)  # nothing new since then
    assert await db.fetchval("SELECT count(*) FROM kavach.trainings") == 1
    assert await store.ask_training("pay", "operator", "staff-1")
    assert await store.ask_training("pay", "operator", "staff-1") is None  # one at a time


async def test_rollback_returns_to_the_earlier_model(db, store):
    await fill(store)
    first = (await train.train_forecast(store, Quick(), "pay", 3))["model"]
    await db.execute("UPDATE kavach.models SET state = 'retired'")
    again = (await train.train_forecast(store, Quick(), "pay", 3))["model"]
    assert await store.roll_back("pay", "forecast", "operator", "staff-1") == first
    assert await store.champion_id("pay", "forecast") == first != again
    assert await store.roll_back("pay", "forecast", "operator", "staff-1") is None
