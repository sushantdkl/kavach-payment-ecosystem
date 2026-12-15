"""Our own request measurements (docs/algorithms/latency-measurement.md).

Every request leaves one raw observation in a bounded buffer. Kavach reads the buffers of all pods
and works out service-wide percentiles from the combined observations. Percentiles themselves are
never calculated here, because percentiles of different pods cannot be averaged.
"""

import time
import uuid
from collections import Counter, deque
from itertools import count

from . import metrics


def outcome_of(status: int) -> str:
    return "ok" if status < 400 else "refused" if status < 500 else "failed"


class RequestMeter:
    """Counts arrivals and records durations. Adding one observation does not block or allocate
    more than one small tuple; the oldest is dropped when the buffer is full."""

    def __init__(self, service: str, pod: str, capacity: int) -> None:
        self.service, self.pod = service, pod
        self.started_id = uuid.uuid4().hex  # changes on restart, so a reader sees counters reset
        self.arrivals: Counter[str] = Counter()  # by endpoint
        self._number = count(1)
        self._recent: deque[tuple] = deque(maxlen=capacity)

    def arrived(self, method: str, route: str) -> int:
        self.arrivals[f"{method} {route}"] += 1
        metrics.ARRIVED.labels(method, route).inc()
        metrics.IN_FLIGHT.inc()
        return time.perf_counter_ns()  # cannot go backwards, unlike the wall clock

    def refused(self, reason: str) -> None:
        metrics.REFUSED.labels(reason).inc()

    def finished(self, method: str, route: str, status: int, started_ns: int) -> int:
        duration = time.perf_counter_ns() - started_ns
        metrics.IN_FLIGHT.dec()
        metrics.COMPLETED.labels(method, route, str(status)).inc()
        metrics.DURATION.labels(method, route).observe(duration / 1e9)
        finished_ms = time.time_ns() // 1_000_000
        self._recent.append(
            (next(self._number), finished_ms, duration // 1000, f"{method} {route}", status)
        )
        return duration

    def since(self, after: int, limit: int = 20_000) -> dict:
        """Observations after number `after`. `lost` says how many were dropped before reading."""
        rows = list(self._recent)
        newer = [r for r in rows if r[0] > after]
        lost = max(newer[0][0] - after - 1, 0) if newer else 0
        page = newer[:limit]
        return {
            "service": self.service,
            "pod": self.pod,
            "started_id": self.started_id,
            "now_ms": time.time_ns() // 1_000_000,
            "arrivals": self.arrivals.copy(),
            # Processor time of this process, so that use can be worked out for the same window.
            "cpu_ms": time.process_time_ns() // 1_000_000,
            "lost": lost,
            "last": page[-1][0] if page else after,
            "more": len(newer) > limit,
            "fields": ["number", "finished_ms", "duration_us", "endpoint", "status", "outcome"],
            "observations": [[*r, outcome_of(r[4])] for r in page],
        }
