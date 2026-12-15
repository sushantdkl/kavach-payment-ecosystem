"""How wrong forecasts were. `actual` and `forecast` hold the same moments in the same order."""

import math
from collections.abc import Sequence

from .descriptive import mean
from .percentiles import nearest_rank


def _pairs(actual: Sequence[float], forecast: Sequence[float]) -> list[tuple[float, float]]:
    if len(actual) != len(forecast) or not actual:
        raise ValueError("the same number of actual values and forecasts is needed, at least one")
    return list(zip(actual, forecast, strict=True))


def mae(actual: Sequence[float], forecast: Sequence[float]) -> float:
    """Mean absolute error: sum(|a - f|) / n"""
    return mean([abs(a - f) for a, f in _pairs(actual, forecast)])


def rmse(actual: Sequence[float], forecast: Sequence[float]) -> float:
    """Root mean squared error: sqrt(sum((a - f)^2) / n). Large misses count for more."""
    return math.sqrt(mean([(a - f) ** 2 for a, f in _pairs(actual, forecast)]))


def smape(actual: Sequence[float], forecast: Sequence[float]) -> float:
    """Symmetric mean absolute percentage error, 0 to 200: mean(200 * |a - f| / (|a| + |f|)).

    Moments when both are 0 were forecast perfectly and count as 0.
    """
    return mean(
        [
            200 * abs(a - f) / (abs(a) + abs(f)) if a or f else 0.0
            for a, f in _pairs(actual, forecast)
        ]
    )


def shortfall(actual: Sequence[float], forecast: Sequence[float]) -> float:
    """Mean of max(a - f, 0): how much demand arrived that was not forecast.

    Forecasting too little causes slow payments; forecasting too much only costs a pod.
    """
    return mean([max(a - f, 0.0) for a, f in _pairs(actual, forecast)])


def relative_shortfall(
    actual: Sequence[float], forecast: Sequence[float], percentile: float, floor: float
) -> float:
    """The shortfall, relative to the forecast, that was not exceeded in `percentile` % of cases."""
    ratios = sorted(max(a - f, 0.0) / max(f, floor) for a, f in _pairs(actual, forecast))
    return nearest_rank(ratios, percentile)
