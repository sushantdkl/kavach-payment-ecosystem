"""What the use cases need from the outside world."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol


@dataclass(frozen=True)
class Pod:
    name: str
    address: str | None
    ready: bool
    created_at: datetime
    ready_at: datetime | None
    leaving: bool = False  # finishing its last requests


@dataclass(frozen=True)
class Workload:
    """One deployment as Kubernetes sees it now."""

    wanted: int
    pods: tuple[Pod, ...]
    cpu_limit: float  # cores per pod

    @property
    def ready(self) -> list[Pod]:
        return [p for p in self.pods if p.ready and not p.leaving]

    @property
    def starting(self) -> list[Pod]:
        return [p for p in self.pods if not p.ready and not p.leaving]


@dataclass(frozen=True)
class PodReading:
    """What one pod measured since we last asked it."""

    pod: str
    endpoints: dict[str, int]  # arrivals
    durations_ms: list[float]
    refused: int
    failed: int
    cpu_ms: float = 0.0  # processor time used
    lost: int = 0


@dataclass(frozen=True)
class Resources:
    """From Prometheus. Each is None when it could not be read."""

    throttled: float | None = None
    memory: float | None = None
    db_wait_ms: float | None = None


@dataclass(frozen=True)
class Settings:
    """What an operator may change for one service."""

    name: str
    mode: str
    headroom: float | None  # None: adaptive
    anomaly_guard: bool
    smallest: int
    largest: int
    objective_ms: float
    manual: int | None = None
    capacity: float | None = None  # standard requests per second per pod
    weights: dict[str, float] = field(default_factory=dict)
    run_id: int | None = None


@dataclass(frozen=True)
class Model:
    id: int
    service: str
    kind: str
    algorithm: str
    schema_version: int
    horizon: int
    trained_to: datetime
    settings: dict[str, Any]
    metrics: dict[str, Any]
    file: bytes


class Cluster(Protocol):
    async def workload(self, service: str) -> Workload: ...
    async def scale(self, service: str, replicas: int) -> None: ...
    async def other_scalers(self) -> set[str]:
        """Services that a HorizontalPodAutoscaler already controls."""


class Telemetry(Protocol):
    async def read(self, service: str, pods: tuple[Pod, ...]) -> tuple[list[PodReading], int]:
        """New measurements of every ready pod, and how many pods did not answer."""

    async def resources(self, service: str) -> Resources: ...


class Forecaster(Protocol):
    def predict_many(self, rows: list[list[float]]) -> list[float]: ...
