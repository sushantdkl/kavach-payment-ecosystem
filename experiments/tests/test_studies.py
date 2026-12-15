from datetime import UTC, datetime, timedelta

import pytest
from kavach_ai.application.dataset import Example

from experiments.studies import replay

START = datetime(2026, 1, 1, tzinfo=UTC)


def example(i: int, now: float, actual: float) -> Example:
    at = START + timedelta(seconds=5 * i)
    return Example(at, "spike", [], 0.0, now, 1.0, (now,), actual)


def test_headroom_costs_pods_and_prevents_shortage():
    found = [example(i, 18.0, 21.0) for i in range(50)]
    forecast = [19.0] * 50
    none = replay(found, forecast, 10, 0.0, 3)
    ten = replay(found, forecast, 10, 0.1, 3)
    assert (none["mean_pods"], none["short_share"]) == (2, 1)
    assert none["missing_per_window"] == pytest.approx(1)
    assert (ten["mean_pods"], ten["short_share"]) == (3, 0)


def test_adaptive_headroom_learns_only_after_the_horizon():
    """Good forecasts, then bad ones: no plan may change before a bad outcome is known."""
    good, horizon = 200, 12
    found = [example(i, 100, 100 if i < good else 140) for i in range(good + horizon)]
    whole = replay(found, [100.0] * len(found), 1, None, horizon)
    only_good = replay(found[:good], [100.0] * good, 1, None, horizon)
    planned_late = whole["mean_pods"] * len(found) - only_good["mean_pods"] * good
    assert planned_late == pytest.approx(horizon * 106)  # still 5%: ceil(100 / 0.95)
