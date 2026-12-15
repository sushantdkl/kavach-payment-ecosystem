"""What the forecasting models see. Everything is known at the moment of the forecast.

Features describe demand only. CPU and latency are left out on purpose: they depend on how many
pods ran, so a model could learn the old scaling decisions instead of the customers.

Values are divided by the recent mean. A flash crowd at 50 requests per second then looks like one
at 500, which matters because tree models cannot predict beyond the targets they were trained on.
"""

import math
from collections.abc import Sequence

from .entities import Window
from .statistics.descriptive import growth, mean, share, slope, standard_deviation
from .statistics.series import ewma

SCHEMA = 1  # raise this whenever the list below changes; a model refuses another version
STEP_SECONDS = 5
NEEDED = 36  # windows of history: three minutes
SHORT = 12  # one minute
FLOOR = 1.0  # standard requests per second; keeps quiet periods from dividing by almost nothing
LAGS = (0, 1, 2, 3, 4, 5, 8, 11)

NAMES = (
    "log_level",
    *(f"lag_{lag}" for lag in LAGS),
    "mean_15s",
    "mean_30s",
    "mean_180s",
    "max_60s",
    "deviation_60s",
    "ewma",
    "slope_30s",
    "growth_30s",
    "acceleration",
    "refused_share",
    "top_endpoint_share",
)


def scale_of(history: Sequence[Window]) -> float:
    return max(mean([w.load for w in history[-SHORT:]]), FLOOR)


def build(history: Sequence[Window]) -> list[float] | None:
    """One row of features for the moment after the last window. None when history is too short."""
    if len(history) < NEEDED:
        return None
    loads = [w.load for w in history[-NEEDED:]]
    scale, now = scale_of(history), loads[-1]
    minute = loads[-SHORT:]
    latest = history[-1]
    row = [
        math.log1p(now),
        *(loads[-1 - lag] / scale for lag in LAGS),
        mean(loads[-3:]) / scale,
        mean(loads[-6:]) / scale,
        mean(loads) / scale,
        max(minute) / scale,
        standard_deviation(minute) / scale,
        ewma(minute, 0.3) / scale,
        slope(loads[-6:]) / scale,
        growth(loads[-7], now, FLOOR),
        ((now - loads[-4]) - (loads[-4] - loads[-7])) / scale,
        share(min(latest.refused, latest.completed), latest.completed),
        share(max(latest.endpoints.values(), default=0), sum(latest.endpoints.values())),
    ]
    return row


def target(history: Sequence[Window], future: float) -> float:
    """What a model learns: the change from now, relative to the recent mean."""
    return (future - history[-1].load) / scale_of(history)


def forecast(history: Sequence[Window], predicted: float) -> float:
    """The inverse of target(), never below zero."""
    return max(history[-1].load + predicted * scale_of(history), 0.0)
