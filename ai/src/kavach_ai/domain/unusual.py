"""How one window differs from the usual mix of requests. Demand itself is judged elsewhere: a busy
day with ordinary requests is not unusual here."""

import statistics
from collections.abc import Mapping, Sequence

from .entities import Window
from .statistics.descriptive import growth, share, variability

SCHEMA = 1
NEEDED = 12
FEWEST = 10  # answers; shares of a handful of requests mean nothing
NAMES = ("refused_share", "failed_share", "mix_distance", "growth_15s", "variability_60s")


def usual_mix(windows: Sequence[Window]) -> dict[str, float]:
    """The average share of every endpoint."""
    total: dict[str, int] = {}
    for window in windows:
        for name, count in window.endpoints.items():
            total[name] = total.get(name, 0) + count
    everything = sum(total.values())
    return {name: count / everything for name, count in total.items()} if everything else {}


def mix_distance(endpoints: Mapping[str, int], usual: Mapping[str, float]) -> float:
    """Total variation distance: half of sum(|share now - usual share|). 0 the same, 1 disjoint."""
    everything = sum(endpoints.values())
    if not everything:
        return 0.0
    names = {*endpoints, *usual}
    return sum(abs(endpoints.get(n, 0) / everything - usual.get(n, 0.0)) for n in names) / 2


def build(history: Sequence[Window], usual: Mapping[str, float]) -> list[float] | None:
    """None when there is too little traffic to judge."""
    if len(history) < NEEDED:
        return None
    # Three windows together: single requests should not look like a pattern.
    last = history[-3:]
    completed = sum(w.completed for w in last)
    if completed < FEWEST:
        return None
    mix: dict[str, int] = {}
    for window in last:
        for name, count in window.endpoints.items():
            mix[name] = mix.get(name, 0) + count
    loads = [w.load for w in history[-NEEDED:]]
    return [
        share(sum(w.refused for w in last), completed),
        share(sum(w.failed for w in last), completed),
        mix_distance(mix, usual),
        growth(loads[-4], loads[-1], 1.0),
        variability(loads),
    ]


class RobustDistance:
    """The simple method that Isolation Forest has to beat.

    For every feature z = |x - median| / (1.4826 * MAD), where MAD is the median distance from the
    median. The score is the largest z. Outliers in the training data hardly move a median.
    """

    def __init__(self, centres: Sequence[float], spreads: Sequence[float]) -> None:
        self.centres, self.spreads = list(centres), list(spreads)

    @classmethod
    def learn(cls, rows: Sequence[Sequence[float]]) -> "RobustDistance":
        columns = list(zip(*rows, strict=True))
        centres = [statistics.median(c) for c in columns]
        spreads = [
            # A feature that is nearly always the same would otherwise make any change infinite.
            max(1.4826 * statistics.median(abs(v - m) for v in column), 0.02)
            for column, m in zip(columns, centres, strict=True)
        ]
        return cls(centres, spreads)

    def score(self, row: Sequence[float]) -> float:
        return max(abs(v - m) / s for v, m, s in zip(row, self.centres, self.spreads, strict=True))
