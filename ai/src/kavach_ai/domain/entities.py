"""What Kavach knows about a service. No customer data appears here, only counts and times."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from .statistics.percentiles import LatencySummary


class Mode(StrEnum):
    OFF = "off"  # measure only
    SHADOW = "shadow"  # also decide and record, but change nothing
    ACTIVE = "active"  # change the number of pods


@dataclass(frozen=True)
class Window:
    """One service measured over a few seconds, all pods together."""

    service: str
    ended_at: datetime
    seconds: float
    arrivals: int
    completed: int
    refused: int  # answered 4xx
    failed: int  # answered 5xx
    load: float  # standard requests per second, see weigh()
    latency: LatencySummary | None = None  # milliseconds; None when nothing finished
    endpoints: dict[str, int] = field(default_factory=dict)  # arrivals by endpoint
    ready: int = 0
    starting: int = 0
    wanted: int = 0
    cpu: float | None = None  # cores used by all pods; None when it could not be read
    throttled: float | None = None  # share of CPU periods in which the limit was hit
    memory: float | None = None  # bytes, all pods
    db_wait_ms: float | None = None  # mean wait for a database connection
    lost: int = 0  # observations dropped before we read them
    unread: int = 0  # ready pods that did not answer

    @property
    def rate(self) -> float:
        return self.arrivals / self.seconds

    @property
    def complete(self) -> bool:
        """Only complete windows may train a model."""
        return not self.lost and not self.unread and self.ready > 0


def weigh(endpoints: dict[str, int], weights: dict[str, float]) -> float:
    """Arrivals as standard requests: sum(count * weight).

    A sign-in costs far more processor time than checking a token. A weight is an endpoint's
    measured cost divided by the cost of the standard request. An unknown endpoint counts as 1.
    """
    return sum(count * weights.get(name, 1.0) for name, count in endpoints.items())
