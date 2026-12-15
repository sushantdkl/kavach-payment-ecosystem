"""Calculations on a series of equally spaced measurements, oldest first."""

from collections.abc import Sequence

from .descriptive import mean, standard_deviation


def ewma(values: Sequence[float], alpha: float) -> float:
    """Exponentially weighted moving average: s = alpha * x + (1 - alpha) * s.

    alpha near 1 follows the newest value; alpha near 0 changes slowly.
    """
    if not 0 < alpha <= 1:
        raise ValueError("alpha must be above 0 and at most 1")
    if not values:
        raise ValueError("at least one value is needed")
    smooth = values[0]
    for value in values[1:]:
        smooth = alpha * value + (1 - alpha) * smooth
    return smooth


def recent(values: Sequence[float], size: int) -> Sequence[float]:
    if size < 1:
        raise ValueError("a window holds at least one value")
    return values[-size:]


def rolling_mean(values: Sequence[float], size: int) -> float:
    return mean(recent(values, size))


def rolling_deviation(values: Sequence[float], size: int) -> float:
    return standard_deviation(recent(values, size))


def autocorrelation(values: Sequence[float], lag: int) -> float:
    """How alike the series is to itself `lag` steps earlier: 1 the same, 0 unrelated.

    sum((x[t] - m)(x[t-lag] - m)) / sum((x[t] - m)^2)
    """
    if not 0 < lag < len(values):
        raise ValueError("the lag must be shorter than the series")
    centre = mean(values)
    moved = [v - centre for v in values]
    total = sum(v * v for v in moved)
    if total == 0:
        return 0.0
    return sum(a * b for a, b in zip(moved[lag:], moved, strict=False)) / total


def strongest_repeat(values: Sequence[float], shortest: int) -> tuple[int, float] | None:
    """The lag with the highest local peak of autocorrelation, and its strength.

    Only lags up to a third of the series are tried, so a "repeat" was seen at least three times.
    """
    last = len(values) // 3
    if last <= shortest:
        return None
    strength = {lag: autocorrelation(values, lag) for lag in range(max(shortest - 1, 1), last + 2)}
    peaks = [
        (s, lag)
        for lag, s in strength.items()
        if shortest <= lag <= last and strength[lag - 1] < s >= strength[lag + 1]
    ]
    if not peaks:
        return None
    best, lag = max(peaks)
    return lag, best
