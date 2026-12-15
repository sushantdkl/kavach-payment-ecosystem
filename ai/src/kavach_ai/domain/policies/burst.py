"""Names the shape of recent demand with rules. It never says "attack": shape cannot show intent."""

import itertools
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from ..statistics.descriptive import growth, mean, slope, variability
from ..statistics.series import strongest_repeat
from .baseline import UNUSUAL, Baseline


class Shape(StrEnum):
    UNKNOWN = "unknown"  # not enough history
    STEADY = "steady"
    SPIKE = "spike"  # far above normal, just begun
    RAMP = "ramp"  # climbing for half a minute or more
    SUSTAINED = "sustained"  # far above normal for over a minute
    RECURRING = "recurring"  # bursts that return at a regular interval
    OSCILLATING = "oscillating"  # fast up and down around one level
    RECOVERING = "recovering"  # coming down after a burst


SUSTAINED_AFTER = 12  # windows: one minute
JUMP = 0.5  # a spike grows by half within 10 seconds
SWINGING = 0.25  # variability of an oscillating minute
REPEAT = 0.5  # autocorrelation of recurring bursts


@dataclass(frozen=True)
class Reading:
    shape: Shape
    distance: float  # bands above normal
    growth: float  # against 10 seconds earlier
    above_for: int  # windows in a row far above normal
    crossings: int  # times demand became far above normal in the history given
    period: int | None  # windows between recurring bursts


def read(loads: Sequence[float], baseline: Baseline) -> Reading:
    """`loads` is up to 15 minutes of demand, oldest first."""
    if len(loads) < 12 or baseline.seen < 60:
        return Reading(Shape.UNKNOWN, 0.0, 0.0, 0, 0, None)
    now = loads[-1]
    above = [baseline.distance(v) > UNUSUAL for v in loads]
    above_for = next((i for i, high in enumerate(reversed(above)) if not high), len(above))
    crossings = sum(b and not a for a, b in itertools.pairwise(above))
    rise = growth(loads[-3], now, max(baseline.mean, 1.0))
    repeat = strongest_repeat(loads, shortest=6) if crossings >= 3 else None
    period = repeat[0] if repeat and repeat[1] >= REPEAT else None
    early, middle, late = _thirds(loads[-9:])
    climbing = early <= middle <= late and now >= 0.9 * max(loads[-9:])

    if period:
        shape = Shape.RECURRING
    elif above_for >= SUSTAINED_AFTER:
        shape = Shape.SUSTAINED
    elif climbing and slope(loads[-9:]) * 9 > baseline.band() * UNUSUAL and rise < JUMP:
        shape = Shape.RAMP
    elif above_for:
        # Below the recent top by a third, it is already on its way down.
        falling = now < max(loads[-12:]) * 2 / 3
        shape = Shape.RECOVERING if falling else Shape.SPIKE
    elif any(above[-12:]):
        shape = Shape.RECOVERING
    elif variability(loads[-12:]) > SWINGING and mean(loads[-12:]) > 2:
        shape = Shape.OSCILLATING
    else:
        shape = Shape.STEADY
    return Reading(shape, baseline.distance(now), rise, above_for, crossings, period)


def _thirds(values: Sequence[float]) -> list[float]:
    size = len(values) // 3
    return [mean(values[i * size : (i + 1) * size]) for i in range(3)]
