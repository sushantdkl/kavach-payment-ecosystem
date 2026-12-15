"""How much of each pod is kept free. 0.10 means a pod is planned to run at 90% of safe capacity."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from ..statistics.percentiles import nearest_rank

SMALLEST, LARGEST = 0.05, 0.30
START = 0.10  # until enough forecasts have been checked
NEEDED = 60  # checked forecasts: five minutes
AIM = 0.05  # demand may exceed the plan in 5% of windows
STEP = 0.02  # how strongly one outcome moves alpha
FLOOR = 1.0


@dataclass(frozen=True)
class Adaptive:
    """Adaptive Conformal Inference (Gibbs & Candes, 2021) on forecast shortfalls.

    shortfall   r = max(actual - forecast, 0) / forecast
    plan for    forecast * (1 + q), where q is the (1 - alpha) percentile of recent r
    after each  alpha += STEP * (AIM - missed), so a miss makes the next plan more careful
    """

    alpha: float = AIM

    def headroom(self, shortfalls: Sequence[float]) -> float:
        if len(shortfalls) < NEEDED:
            return START
        percentile = 100 * (1 - min(max(self.alpha, 0.001), 0.5))
        q = nearest_rank(sorted(shortfalls), round(percentile, 3))
        # replicas = forecast / (C * (1 - h)) must equal forecast * (1 + q) / C
        return clamp(q / (1 + q))

    def after(self, missed: bool) -> "Adaptive":
        moved = self.alpha + STEP * (AIM - (1.0 if missed else 0.0))
        return replace(self, alpha=min(max(moved, -0.1), 0.5))


def shortfall(actual: float, forecast: float) -> float:
    return max(actual - forecast, 0.0) / max(forecast, FLOOR)


def clamp(value: float) -> float:
    return min(max(value, SMALLEST), LARGEST)
