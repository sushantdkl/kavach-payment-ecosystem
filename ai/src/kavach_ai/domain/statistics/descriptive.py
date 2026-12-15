"""Means, spread, rates and change. Formulas and worked examples: docs/algorithms/."""

import math
from collections.abc import Sequence


def _checked(values: Sequence[float]) -> Sequence[float]:
    if not values:
        raise ValueError("at least one value is needed")
    if not all(math.isfinite(v) for v in values):
        raise ValueError("every value must be a finite number")
    return values


def mean(values: Sequence[float]) -> float:
    """sum(x) / n"""
    return math.fsum(_checked(values)) / len(values)


def standard_deviation(values: Sequence[float]) -> float:
    """sqrt(sum((x - mean)^2) / n). Population form: the window is all that is being described."""
    centre = mean(values)
    return math.sqrt(math.fsum((v - centre) ** 2 for v in values) / len(values))


def variability(values: Sequence[float]) -> float:
    """Coefficient of variation: standard deviation / mean. 0 when the mean is 0."""
    centre = mean(values)
    return standard_deviation(values) / abs(centre) if centre else 0.0


def rate(count: int, seconds: float) -> float:
    """Events per second."""
    if count < 0 or not seconds > 0:
        raise ValueError("a rate needs a count of at least 0 and a time above 0")
    return count / seconds


def share(part: int, whole: int) -> float:
    """part / whole, and 0 when nothing happened. Used for error and refusal rates."""
    if not 0 <= part <= whole:
        raise ValueError("the part must lie between 0 and the whole")
    return part / whole if whole else 0.0


def growth(before: float, now: float, floor: float) -> float:
    """(now - before) / max(before, floor). The floor stops 1 -> 3 looking like a flood."""
    if not floor > 0:
        raise ValueError("the floor must be above 0")
    return (now - before) / max(before, floor)


def slope(values: Sequence[float]) -> float:
    """Least-squares change per step: sum((i - mean_i)(x - mean_x)) / sum((i - mean_i)^2)."""
    centre = mean(values)
    n = len(values)
    if n < 2:
        return 0.0
    middle = (n - 1) / 2
    above = math.fsum((i - middle) * (v - centre) for i, v in enumerate(values))
    return above / math.fsum((i - middle) ** 2 for i in range(n))


def counter_increase(before: int, now: int, restarted: bool) -> int:
    """How much a counter grew. After a restart it began again at 0."""
    if restarted:
        return now
    if now < before:
        raise ValueError("the counter went down without a restart")
    return now - before
