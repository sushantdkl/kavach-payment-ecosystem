import asyncio
import random

import pytest

from experiments.client import Outcome, Record, send
from experiments.people import ATTACKS, AUTH, MIXES, PAY, People, address
from experiments.runner import describe
from experiments.workloads import FAMILIES, arrivals, make


@pytest.mark.parametrize("family", FAMILIES)
def test_plans_repeat_exactly_and_stay_in_range(family):
    for seed in range(40):
        plan = make(family, seed)
        assert describe(plan) == describe(make(family, seed))
        assert len(plan.levels) == len(plan.abnormal_levels) == 600
        assert 0 < min(plan.levels) and max(plan.levels) <= 6
        assert bool(plan.abnormal) == family.startswith("attack")
    assert describe(make(family, 1)) != describe(make(family, 2))


def test_attack_like_parts_are_labelled_exactly():
    plan = make("attack_credentials", 3)
    [[start, end]] = plan.abnormal
    assert all((level > 0) == (start <= t < end) for t, level in enumerate(plan.abnormal_levels))


def test_arrivals_follow_the_rate():
    moments = arrivals([50.0] * 200 + [0.0] * 10 + [200.0] * 50, random.Random(1))
    assert moments == sorted(moments)
    assert sum(m < 200 for m in moments) == pytest.approx(10_000, rel=0.03)
    assert not [m for m in moments if 200 <= m < 210]
    assert sum(m >= 210 for m in moments) == pytest.approx(10_000, rel=0.03)


async def test_requests_leave_on_time_even_when_answers_are_slow():
    async def slow(http, r):
        await asyncio.sleep(0.3)
        return "slow", 200

    outcome = await send([(i / 100, slow) for i in range(100)], 1, 1)
    assert len(outcome.records) == 100 and outcome.unsent == 0
    assert all(r.sent - r.planned < 0.1 for r in outcome.records)
    assert outcome.summary(200)["over_objective_share"] == 1


async def test_what_cannot_be_sent_is_reported():
    async def stuck(http, r):
        await asyncio.sleep(0.2)
        return "stuck", 200

    outcome = await send([(0.0, stuck)] * 30, 0.1, 1, most_open=10)
    assert (len(outcome.records), outcome.unsent) == (10, 20)


def test_summary_counts_failed_windows():
    good = [Record(t / 10, t / 10, t / 10 + 0.05, "x", 200) for t in range(50)]
    bad = [Record(5 + t / 10, 5 + t / 10, 5 + t / 10 + 0.05, "x", 503) for t in range(50)]
    found = Outcome(0, 10, good + bad).summary(100)
    assert (found["windows"], found["windows_failed"], found["answered_share"]) == (2, 1, 0.5)


def test_the_client_can_only_reach_its_own_cluster():
    assert AUTH == "http://backend-auth:8000" and PAY == "http://backend-payments:8000"
    people = People("x" * 24, "7295", 1, 2, 1)
    for mix in MIXES.values():
        assert all(hasattr(people, name) for name in mix)
    for targets in ATTACKS.values():
        assert all(hasattr(people, name) for name in targets.values())
    assert address(1) == "198.18.0.1" and address(70_000).startswith("198.19.")
