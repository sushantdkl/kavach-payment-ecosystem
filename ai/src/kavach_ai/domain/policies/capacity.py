"""Safe capacity of one pod, and how many pods a demand needs."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

CAREFUL = 0.8  # plan for 80% of the highest rate that kept the objective


@dataclass(frozen=True)
class Level:
    """One step of a capacity measurement: a constant rate, held long enough to settle."""

    offered: float  # standard requests per second sent to the one pod
    answered: float
    p95_ms: float
    error_share: float


@dataclass(frozen=True)
class Objective:
    p95_ms: float
    error_share: float = 0.01

    def holds(self, level: Level) -> bool:
        kept_up = level.answered >= 0.97 * level.offered
        return kept_up and level.p95_ms <= self.p95_ms and level.error_share <= self.error_share


def highest_safe(levels: Sequence[Level], objective: Objective) -> float:
    """The last rate before the first failure. A lucky pass above a failure does not count."""
    best = 0.0
    for level in sorted(levels, key=lambda each: each.offered):
        if not objective.holds(level):
            break
        best = level.offered
    return best


def safe_capacity(repeats: Sequence[float]) -> float:
    """The middle of the repeated measurements, with a margin."""
    if not repeats or median(repeats) <= 0:
        raise ValueError("most repeats need at least one rate that kept the objective")
    return CAREFUL * median(repeats)


def replicas_for(demand: float, capacity: float, headroom: float) -> int:
    """ceil(demand / (capacity * (1 - headroom)))"""
    if demand < 0 or not capacity > 0 or not 0 <= headroom < 1:
        raise ValueError("demand must be 0 or more, capacity above 0, headroom from 0 up to 1")
    exact = demand / (capacity * (1 - headroom))
    # 90 / (50 * 0.9) is 2.0000000000000004 in floating point and must not become 3.
    return math.ceil(round(exact, 9))
