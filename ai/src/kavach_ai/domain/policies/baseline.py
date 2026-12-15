"""What is normal for a service, learned from normal moments only."""

import math
from dataclasses import dataclass, replace

# About ten minutes of memory with five-second windows: alpha = 2 / (120 + 1).
ALPHA = 2 / 121
SETTLED = 60  # windows before the baseline may judge anything
UNUSUAL = 3.0  # standard deviations
ACCEPT_AFTER = 360  # windows: after 30 minutes a new level is the new normal


@dataclass(frozen=True)
class Baseline:
    """Exponentially weighted mean and variance, and how long demand has stayed unusual."""

    mean: float = 0.0
    variance: float = 0.0
    seen: int = 0
    away: int = 0
    away_mean: float = 0.0

    @property
    def deviation(self) -> float:
        return math.sqrt(self.variance)

    def band(self, floor: float = 1.0) -> float:
        """One "step" of unusualness. At least 10% of the mean and at least the floor, because a
        perfectly steady service would otherwise call any change unusual."""
        return max(self.deviation, 0.1 * self.mean, floor)

    def distance(self, value: float) -> float:
        """How many bands above (or below) normal. 0 until enough has been seen."""
        if self.seen < SETTLED:
            return 0.0
        return (value - self.mean) / self.band()


def learn(baseline: Baseline, value: float, suspicious: bool = False) -> Baseline:
    """The baseline after one more window.

    Unusual values are counted but not learned, so a burst cannot redefine normal. If demand stays
    at a new level for 30 minutes it is not a burst any more, and the baseline moves there.
    """
    if suspicious or abs(baseline.distance(value)) > UNUSUAL:
        away = baseline.away + 1
        centre = baseline.away_mean + (value - baseline.away_mean) / away
        if away < ACCEPT_AFTER or suspicious:
            return replace(baseline, away=away, away_mean=centre)
        return Baseline(mean=centre, variance=(0.1 * centre) ** 2, seen=SETTLED)
    if baseline.seen == 0:
        return Baseline(mean=value, seen=1)
    # While young, weigh all values equally; later, forget old ones.
    alpha = max(ALPHA, 1 / (baseline.seen + 1))
    change = value - baseline.mean
    return Baseline(
        mean=baseline.mean + alpha * change,
        variance=(1 - alpha) * (baseline.variance + alpha * change * change),
        seen=baseline.seen + 1,
    )
