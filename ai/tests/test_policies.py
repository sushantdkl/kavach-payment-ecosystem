import math
import random
from datetime import UTC, datetime, timedelta

import pytest

from kavach_ai.domain import features
from kavach_ai.domain.entities import Window, weigh
from kavach_ai.domain.policies import baseline, burst, capacity, headroom, learning
from kavach_ai.domain.policies.baseline import Baseline, learn
from kavach_ai.domain.policies.burst import Shape
from kavach_ai.domain.policies.capacity import Level, Objective, replicas_for
from kavach_ai.domain.policies.decision import Action, Limits, Situation, decide, turns

T0 = datetime(2026, 12, 15, tzinfo=UTC)


def windows(loads, **extra):
    return [
        Window("pay", T0 + timedelta(seconds=5 * i), 5, int(v * 5), int(v * 5), 0, 0, v, **extra)
        for i, v in enumerate(loads)
    ]


# Replicas


@pytest.mark.parametrize(
    ("demand", "keep", "pods"),
    [(138, 0.05, 3), (138, 0.10, 4), (188, 0.05, 4), (188, 0.10, 5), (90, 0.10, 2), (0, 0.1, 0)],
)
def test_the_table_in_the_documentation(demand, keep, pods):
    assert replicas_for(demand, 50, keep) == pods


def test_chosen_pods_always_have_room_and_one_fewer_would_not():
    r = random.Random(1)
    for _ in range(2000):
        demand, cap, keep = r.uniform(0.1, 900), r.uniform(5, 120), r.uniform(0, 0.4)
        n = replicas_for(demand, cap, keep)
        assert n * cap * (1 - keep) >= demand * (1 - 1e-8)
        assert (n - 1) * cap * (1 - keep) < demand


def test_capacity_is_the_last_rate_before_the_first_failure():
    levels = [Level(r, r, p, 0) for r, p in ((10, 40), (20, 60), (30, 300), (40, 90))]
    goal = Objective(p95_ms=200)
    assert capacity.highest_safe(levels, goal) == 20
    assert not goal.holds(Level(50, 40, 50, 0))  # answered too few
    assert not goal.holds(Level(50, 50, 50, 0.02))
    assert capacity.safe_capacity([50, 60, 40]) == 40
    assert capacity.safe_capacity([0, 50, 60]) == 40  # a bad repeat counts, it is not measured anew
    with pytest.raises(ValueError, match="repeat"):
        capacity.safe_capacity([0, 0, 50])


def test_expensive_requests_weigh_more():
    weights = {"login": 1.0, "validate": 0.05}
    assert weigh({"login": 10, "validate": 100, "new": 2}, weights) == 17


# Baseline and shape


def settled(level=50.0, noise=2.0, count=200):
    b, r = Baseline(), random.Random(3)
    for _ in range(count):
        b = learn(b, r.gauss(level, noise))
    return b


def test_baseline_finds_the_level():
    b = settled()
    assert b.mean == pytest.approx(50, abs=1.5) and b.deviation == pytest.approx(2, abs=1)


def test_a_burst_does_not_redefine_normal():
    before = settled()
    after = before
    for _ in range(baseline.ACCEPT_AFTER - 1):
        after = learn(after, 400.0)
    assert after.mean == before.mean and after.variance == before.variance
    assert learn(after, 400.0).mean == pytest.approx(400)  # 30 minutes later it is the new level


def test_suspicious_windows_never_become_normal():
    b = settled()
    for _ in range(3 * baseline.ACCEPT_AFTER):
        b = learn(b, 400.0, suspicious=True)
    assert b.mean == pytest.approx(50, abs=1.5)


def shape_of(tail, level=50.0):
    r = random.Random(5)
    loads = [r.gauss(level, 1.5) for _ in range(120)] + list(tail)
    return burst.read(loads[-180:], settled(level)).shape


def test_shapes():
    r = random.Random(6)
    assert shape_of([]) is Shape.STEADY
    assert shape_of([51, 200, 210]) is Shape.SPIKE
    assert shape_of([200] * 14) is Shape.SUSTAINED
    assert shape_of([50 + 6 * i for i in range(1, 11)]) is Shape.RAMP
    assert shape_of([200, 210, 200, 120]) is Shape.RECOVERING
    assert shape_of([200, 210, 60, 52, 51]) is Shape.RECOVERING
    assert shape_of([35, 62] * 8) is Shape.OSCILLATING
    cycle = [200 + r.gauss(0, 3)] * 4 + [50 + r.gauss(0, 1)] * 14
    assert shape_of(cycle * 6) is Shape.RECURRING
    assert burst.read([5] * 5, Baseline()).shape is Shape.UNKNOWN


# Headroom


def test_headroom_follows_forecast_errors():
    h = headroom.Adaptive()
    assert h.headroom([0.5] * 10) == headroom.START  # too few to judge
    assert h.headroom([0.0] * 100) == headroom.SMALLEST
    assert h.headroom([0.25] * 100) == pytest.approx(0.2)  # q / (1 + q)
    assert h.headroom([3.0] * 100) == headroom.LARGEST


def test_headroom_becomes_careful_after_a_miss_and_relaxes_slowly():
    h = headroom.Adaptive()
    missed, kept = h.after(True), h.after(False)
    assert missed.alpha < h.alpha < kept.alpha
    assert (h.alpha - missed.alpha) == pytest.approx(19 * (kept.alpha - h.alpha))


def test_headroom_misses_about_as_often_as_intended():
    """On errors whose size changes over time, with the limits of 5% and 30% out of the way."""
    r, h, seen, misses = random.Random(9), headroom.Adaptive(), [], []
    for i in range(6000):
        spread = 0.1 + 0.08 * math.sin(i / 300)
        error = max(r.gauss(0, spread), 0)
        if len(seen) >= 60:
            percentile = 100 * (1 - min(max(h.alpha, 0.001), 0.5))
            q = headroom.nearest_rank(sorted(seen[-240:]), round(percentile, 3))
            misses.append(error > q)
            h = h.after(misses[-1])
        seen.append(error)
    assert sum(misses) / len(misses) == pytest.approx(headroom.AIM, abs=0.01)


# Decisions


def situation(**changes):
    values = {"demand": 100, "forecast": 100, "capacity": 50, "headroom": 0.1, "wanted": 3}
    return Situation(**{**values, "ready": changes.get("wanted", 3), **changes})


LIMITS = Limits()


def test_enough_pods():
    d = decide(situation(), LIMITS)
    assert (d.action, d.replicas, d.reasons) == (Action.MAINTAIN, 3, ("enough_pods",))


def test_forecast_adds_pods_before_demand_needs_them():
    d = decide(situation(forecast=200), LIMITS)
    assert (d.action, d.replicas) == (Action.UP_PROACTIVE, 5)


def test_a_low_forecast_cannot_argue_real_demand_away():
    d = decide(situation(demand=200, forecast=10), LIMITS)
    assert (d.action, d.replicas) == (Action.UP_REACTIVE, 5)


def test_without_a_model_it_reacts():
    d = decide(situation(demand=200, forecast=None), LIMITS)
    assert d.action is Action.UP_REACTIVE and "no_trusted_forecast" in d.reasons


def test_large_rises_go_in_steps_and_smaller_ones_when_unusual():
    assert decide(situation(demand=430), LIMITS).replicas == 7
    d = decide(situation(demand=430, unusual=True), LIMITS)
    assert d.replicas == 5 and "step_limited_unusual" in d.reasons


def test_never_above_the_maximum_or_the_budget():
    d = decide(situation(demand=5000, wanted=8), LIMITS)
    assert d.replicas == 10 and "at_maximum" in d.reasons and d.need == 112
    assert decide(situation(demand=5000, room_for=4), LIMITS).replicas == 4
    assert decide(situation(demand=5000, wanted=10), LIMITS).action is Action.MAINTAIN


def test_old_measurements_change_nothing():
    d = decide(situation(demand=900, age_seconds=16), LIMITS)
    assert (d.action, d.replicas) == (Action.REJECT, 3)


def test_pods_that_cannot_start_and_a_full_database_stop_growth():
    assert decide(situation(demand=300, starting_seconds=61), LIMITS).action is Action.DELAY
    d = decide(situation(demand=300, db_waiting=True, cpu_share=0.3), LIMITS)
    assert d.reasons == ("database_is_the_limit",)
    busy = decide(situation(demand=300, db_waiting=True, cpu_share=0.9), LIMITS)
    assert busy.action is Action.UP_REACTIVE


def test_slow_answers_with_busy_processors_add_a_pod_whatever_the_formula_says():
    d = decide(situation(slow=True, cpu_share=0.95), LIMITS)
    assert (d.action, d.replicas) == (Action.UP_REACTIVE, 4)
    assert decide(situation(slow=True, cpu_share=0.2), LIMITS).action is Action.MAINTAIN
    # A new pod is already on its way, so wait for it.
    waiting = decide(situation(slow=True, cpu_share=0.95, ready=2), LIMITS)
    assert waiting.action is Action.MAINTAIN


def test_pods_are_removed_one_by_one_and_only_after_a_quiet_minute():
    low = {"demand": 40, "forecast": 40, "wanted": 6}
    quiet = decide(situation(**low, recent_needs=[1] * 12), LIMITS)
    assert (quiet.action, quiet.replicas) == (Action.DOWN, 5)
    for changes, reason in (
        ({"recent_needs": [1] * 11}, "watching_for_lower_demand"),
        ({"recent_needs": [6] + [1] * 11}, "recently_needed"),
        ({"recent_needs": [1] * 12, "since_change": 2}, "cooldown"),
        ({"recent_needs": [1] * 12, "slow": True}, "still_slow"),
        ({"recent_needs": [1] * 12, "complete": False}, "measurements_incomplete"),
        ({"recent_needs": [1] * 12, "turns": 4}, "watching_for_lower_demand"),
    ):
        d = decide(situation(**low, **changes), LIMITS)
        assert d.replicas == 6 and reason in d.reasons, reason


def test_an_operator_decides_within_the_limits():
    assert decide(situation(manual=7, age_seconds=99), LIMITS).replicas == 7
    assert decide(situation(manual=70), LIMITS).replicas == 10


def test_a_noisy_load_does_not_make_the_pods_flap():
    r, limits = random.Random(2), Limits()
    wanted, needs, changes = 3, [], []
    for i in range(720):  # one hour around a level where 2 and 3 pods alternate
        load = r.gauss(90, 8)
        since = i - changes[-1][0] if changes else 1000
        d = decide(
            situation(
                demand=load, forecast=load, wanted=wanted, recent_needs=needs, since_change=since
            ),
            limits,
        )
        needs.append(d.need)
        if d.replicas != wanted:
            changes.append((i, d.replicas - wanted))
            wanted = d.replicas
    assert turns([c for _, c in changes]) <= 6


def test_turns():
    assert turns([1, 2, -1, -1, 3, 0, -1]) == 3 and turns([]) == 0


# Features and learning


def test_features_need_history_and_ignore_size():
    assert features.build(windows([10] * 35)) is None
    small = windows([10] * 30 + [20, 30, 40, 50, 60, 70], endpoints={"a": 1})
    large = windows([100] * 30 + [200, 300, 400, 500, 600, 700], endpoints={"a": 1})
    a, b = features.build(small), features.build(large)
    assert len(a) == len(features.NAMES) == len(set(features.NAMES))
    assert a[1:] == pytest.approx(b[1:])  # only log_level knows the size


def test_features_cannot_see_the_future():
    past = windows([10 + i % 7 for i in range(60)])
    assert features.build(past[:40]) == features.build((past + windows([999] * 5))[:40])


def test_target_and_forecast_undo_each_other():
    history = windows([10 + i for i in range(40)])
    assert features.forecast(history, features.target(history, 77.0)) == pytest.approx(77)
    assert features.forecast(history, -100) == 0


def test_reasons_to_train():
    ask = learning.reason_to_train
    assert ask(100, None, None, None) is None
    assert ask(800, None, None, None) == "first_model"
    assert ask(800, 1, 3.1, 2.0) == "forecasts_got_worse"
    assert ask(1500, 1, 2.0, 2.0) == "enough_new_data"
    assert ask(800, 7, 2.0, 2.0) == "scheduled"
    assert ask(800, 1, 2.0, 2.0) is None


def test_promotion_needs_every_condition():
    old = learning.Score(10, 5, {"spike": 20, "steady": 2})
    assert learning.may_replace(learning.Score(9, 5, {"spike": 19, "steady": 2}), old) == (True, [])
    _, why = learning.may_replace(learning.Score(9.9, 6, {"spike": 22, "new": 9}), old)
    assert why == ["not_3_percent_better", "misses_more_of_rising_demand", "worse_on_spike"]


def test_trust():
    assert learning.still_trusted([100] * 59, [1] * 59)
    assert learning.still_trusted([10] * 60, [10] * 60)
    assert not learning.still_trusted([20] * 60, [10] * 60)
