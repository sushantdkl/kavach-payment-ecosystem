"""Percentiles by the nearest-rank method, from raw observations.

    rank = ceil(p / 100 * n)      the value at that position of the sorted list, counting from 1

The answer is always a duration that really happened. Nothing is interpolated or estimated.
"""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction


def rank(percentile: float, count: int) -> int:
    if not 0 < percentile <= 100:
        raise ValueError("a percentile must be above 0 and at most 100")
    if count < 1:
        raise ValueError("at least one observation is needed")
    # Exact arithmetic. In floating point 99.9 / 100 * 1000 is slightly above 999, and rounding
    # up would then give the wrong observation.
    return math.ceil(Fraction(str(percentile)) * count / 100)


def nearest_rank(ordered: Sequence[float], percentile: float) -> float:
    """`ordered` must already be sorted, so several percentiles need only one sort."""
    return ordered[rank(percentile, len(ordered)) - 1]


def enough_for(percentile: float, count: int) -> bool:
    """Whether at least one observation lies beyond the percentile.

    With fewer, P99 is simply the slowest request: 1 of 100 can lie beyond it only when n >= 100.
    """
    return count * (100 - Fraction(str(percentile))) >= 100


@dataclass(frozen=True)
class LatencySummary:
    count: int
    average: float
    minimum: float
    maximum: float
    percentiles: dict[float, float]
    limited: tuple[float, ...]  # percentiles with too few observations to trust


def summarise(
    durations: Iterable[float], wanted: Sequence[float] = (50, 95, 99)
) -> LatencySummary | None:
    """None when nothing was observed: no traffic is not the same as a latency of 0."""
    values = list(durations)
    if any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("a duration must be a finite number, 0 or above")
    if not values:
        return None
    ordered = sorted(values)
    return LatencySummary(
        count=len(ordered),
        average=math.fsum(ordered) / len(ordered),
        minimum=ordered[0],
        maximum=ordered[-1],
        percentiles={p: nearest_rank(ordered, p) for p in wanted},
        limited=tuple(p for p in wanted if not enough_for(p, len(ordered))),
    )


def combine(per_pod: Iterable[Sequence[float]]) -> list[float]:
    """All pods' observations together. Percentiles of pods are never averaged: a pod that served
    10 requests would count as much as one that served 1,000."""
    return [duration for pod in per_pod for duration in pod]
