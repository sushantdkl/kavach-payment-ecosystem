"""The comparison, decided before it runs (docs/experiments/protocol.md). Changing a number after
the first comparison run would be a deviation and has to be written down there."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from kavach_ai.domain.policies.capacity import replicas_for
from kavach_ai.domain.statistics.descriptive import mean
from kavach_ai.domain.statistics.percentiles import nearest_rank

from .workloads import Plan, make

LARGEST = 8
PEAK = 6.0  # the highest average rate in a plan is about six times the normal rate
SHARE = 0.75  # of what LARGEST pods can serve safely, which the highest rate may need
SECONDS = 600
QUIET = 190  # seconds before a run: the model needs three minutes of history

FAMILIES = ("spike", "flash_crowd", "ramp", "recurring", "attack_credentials")
BLOCKS = 5
TUNING_FAMILIES = ("flash_crowd", "ramp", "recurring")
TUNING_TARGETS = (200, 250, 300, 350)  # millicores per pod; a pod may use 500
COMPONENT_FAMILIES = ("flash_crowd", "recurring")
COMPONENTS = ("kavach-0", "kavach-5", "kavach-10", "kavach-adaptive")

# Different seeds, so nothing is tuned on a plan that later judges it.
TUNING_SEED, FINAL_SEED = 800_000, 900_000


@dataclass(frozen=True)
class Tuned:
    target: int
    failed_share: float  # of five-second windows
    pod_seconds: float


def best_target(found: Iterable[Tuned]) -> Tuned:
    """The fewest failed windows. Within one percentage point of the best, the cheapest."""
    every = list(found)
    least = min(t.failed_share for t in every)
    return min((t for t in every if t.failed_share <= least + 0.01), key=lambda t: t.pod_seconds)


def static_pods(plans: Sequence[Plan], normal_rate: float, capacity: float) -> int:
    """Enough for 95% of the seconds of the tuning plans, with 10% headroom. This is what someone
    would choose who knows past demand but not the next surprise."""
    rates = sorted(
        normal_rate * (level + extra)
        for plan in plans
        for level, extra in zip(
            plan.levels, plan.abnormal_levels or [0.0] * plan.seconds, strict=True
        )
    )
    return min(max(replicas_for(nearest_rank(rates, 95), capacity, 0.1), 1), LARGEST)


def tuning_plans() -> list[Plan]:
    return [make(family, TUNING_SEED + 1, SECONDS) for family in TUNING_FAMILIES]


def summarise_tuning(rows: Iterable[tuple[int, float, float]]) -> list[Tuned]:
    """Rows are (target, share of failed windows, pod-seconds) of single runs."""
    by_target: dict[int, list[tuple[float, float]]] = {}
    for target, failed, used in rows:
        by_target.setdefault(target, []).append((failed, used))
    return [
        Tuned(target, mean([f for f, _ in runs]), mean([u for _, u in runs]))
        for target, runs in sorted(by_target.items())
    ]
