"""Our own calculations, against hand-worked answers and against NumPy on the same input."""

import math
import random

import numpy as np
import pytest

from kavach_ai.domain.statistics import accuracy, descriptive, series
from kavach_ai.domain.statistics.percentiles import (
    combine,
    enough_for,
    nearest_rank,
    rank,
    summarise,
)

SHAPES = {
    "even": lambda r: r.uniform(0, 100),
    "long tail": lambda r: r.lognormvariate(3, 1.2),
    "many equal": lambda r: float(r.randint(1, 5)),
}


def test_the_worked_example_in_the_documentation():
    ordered = [12, 15, 18, 20, 22, 25, 30, 45, 80, 400]
    assert [rank(p, 10) for p in (50, 95, 99)] == [5, 10, 10]
    assert nearest_rank(ordered, 50) == 22
    assert nearest_rank(ordered, 95) == 400
    assert nearest_rank(ordered, 90) == 80


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("count", [1, 2, 3, 19, 20, 21, 99, 100, 101, 1000, 4321])
def test_percentiles_equal_numpys_nearest_rank(shape, count):
    """NumPy calls the nearest-rank definition "inverted_cdf"."""
    values = [SHAPES[shape](random.Random(i)) for i in range(count)]
    wanted = (1, 25, 50, 75, 90, 95, 99, 99.9, 100)
    ours = summarise(values, wanted).percentiles
    for p in wanted:
        # NumPy is given the exact rank as a fraction that rounds up to the same position.
        theirs = np.percentile(values, 100 * (rank(p, count) - 0.5) / count, method="inverted_cdf")
        assert ours[p] == theirs
        if (p * count) % 100:  # away from exact boundaries, where NumPy's rounding can differ
            assert ours[p] == np.percentile(values, p, method="inverted_cdf")


def test_rank_is_exact_where_floating_point_is_not():
    assert rank(99.9, 1000) == 999
    assert rank(55, 100) == 55 and math.ceil(55 / 100 * 100) == 56  # why fractions are used
    assert rank(100, 7) == 7 and rank(0.1, 7) == 1


def test_one_slow_request_moves_the_top_but_not_the_middle():
    calm = summarise([10.0] * 99 + [10_000.0])
    assert calm.percentiles == {50: 10.0, 95: 10.0, 99: 10.0}
    assert calm.maximum == 10_000 and calm.average == pytest.approx(109.9)


def test_bad_input_is_refused_and_nothing_is_not_zero():
    assert summarise([]) is None
    for bad in ([-1.0], [math.nan], [math.inf]):
        with pytest.raises(ValueError, match="duration"):
            summarise(bad)
    for p in (0, -5, 100.1):
        with pytest.raises(ValueError, match="percentile"):
            rank(p, 10)


def test_small_samples_are_marked():
    assert [enough_for(95, n) for n in (19, 20)] == [False, True]
    assert [enough_for(99, n) for n in (99, 100)] == [False, True]
    assert summarise([1.0] * 50).limited == (99,)


def test_pods_are_combined_not_averaged():
    """A busy fast pod and a quiet slow one."""
    fast, slow = [10.0] * 990, [1000.0] * 10
    together = summarise(combine([fast, slow])).percentiles[95]
    averaged = (summarise(fast).percentiles[95] + summarise(slow).percentiles[95]) / 2
    assert together == 10.0 and averaged == 505.0


@pytest.mark.parametrize("shape", SHAPES)
def test_descriptive_statistics_equal_numpys(shape):
    values = [SHAPES[shape](random.Random(i)) for i in range(500)]
    assert descriptive.mean(values) == pytest.approx(np.mean(values), rel=1e-12)
    assert descriptive.standard_deviation(values) == pytest.approx(np.std(values), rel=1e-12)
    line = np.polyfit(range(500), values, 1)[0]
    assert descriptive.slope(values) == pytest.approx(line, rel=1e-6)
    for lag in (1, 7, 100):
        moved = np.array(values) - np.mean(values)
        expected = (moved[lag:] * moved[:-lag]).sum() / (moved**2).sum()
        assert series.autocorrelation(values, lag) == pytest.approx(expected, rel=1e-9)


def test_simple_calculations():
    assert descriptive.mean([2, 4, 9]) == 5
    assert descriptive.standard_deviation([2, 4, 4, 4, 5, 5, 7, 9]) == 2
    assert descriptive.variability([2, 4, 4, 4, 5, 5, 7, 9]) == pytest.approx(0.4)
    assert descriptive.variability([0, 0]) == 0
    assert descriptive.rate(250, 5) == 50
    assert descriptive.share(3, 12) == 0.25 and descriptive.share(0, 0) == 0
    assert descriptive.growth(50, 75, floor=5) == 0.5
    assert descriptive.growth(1, 3, floor=10) == 0.2
    assert descriptive.slope([1, 3, 5, 7]) == 2 and descriptive.slope([9]) == 0
    assert descriptive.counter_increase(10, 15, restarted=False) == 5
    assert descriptive.counter_increase(10, 4, restarted=True) == 4
    for call in (
        lambda: descriptive.mean([]),
        lambda: descriptive.mean([1, math.nan]),
        lambda: descriptive.rate(1, 0),
        lambda: descriptive.share(5, 4),
        lambda: descriptive.counter_increase(10, 4, restarted=False),
    ):
        with pytest.raises(ValueError):
            call()


def test_smoothing():
    assert series.ewma([10, 20], alpha=0.5) == 15
    assert series.ewma([10, 20, 20], alpha=0.5) == 17.5
    assert series.ewma([1, 2, 3], alpha=1) == 3
    assert series.rolling_mean([1, 2, 3, 4], 2) == 3.5
    assert series.rolling_deviation([0, 0, 1, 3], 2) == 1


def test_repeats_are_found_only_when_they_are_there():
    wave = [10 + 5 * math.sin(2 * math.pi * i / 24) for i in range(120)]
    lag, strength = series.strongest_repeat(wave, shortest=6)
    assert lag == 24 and strength > 0.7
    noise = [random.Random(i).random() for i in range(120)]
    found = series.strongest_repeat(noise, shortest=6)
    assert found is None or found[1] < 0.4
    assert series.strongest_repeat([1.0] * 120, shortest=6) is None


def test_accuracy():
    actual, forecast = [100, 200, 0], [110, 180, 0]
    assert accuracy.mae(actual, forecast) == 10
    assert accuracy.rmse(actual, forecast) == pytest.approx(math.sqrt(500 / 3))
    assert accuracy.smape(actual, forecast) == pytest.approx((200 * 10 / 210 + 200 * 20 / 380) / 3)
    assert accuracy.shortfall(actual, forecast) == pytest.approx(20 / 3)
    assert accuracy.relative_shortfall(actual, forecast, 100, floor=1) == pytest.approx(20 / 180)
    with pytest.raises(ValueError, match="same number"):
        accuracy.mae([1], [1, 2])
