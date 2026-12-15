"""Turns measurements and a forecast into a number of pods. A pure function: the same input always
gives the same answer, in tests, in replay, in SHADOW and in ACTIVE (ADR 0008)."""

import itertools
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from .capacity import replicas_for


class Action(StrEnum):
    MAINTAIN = "maintain"
    UP_PROACTIVE = "scale_up_proactive"  # the forecast needs more pods than the demand now
    UP_REACTIVE = "scale_up_reactive"  # the demand now already needs them
    DOWN = "scale_down"
    DELAY = "delay"  # a change is wanted, but not yet
    REJECT = "reject"  # a change would be unsafe


@dataclass(frozen=True)
class Limits:
    smallest: int = 1
    largest: int = 10
    step_up: int = 4  # most pods added at once
    step_up_unusual: int = 2  # the same, while the workload looks unusual
    step_down: int = 1
    wait_down: int = 12  # windows: demand must stay low for a minute
    cooldown: int = 3  # windows after any change before a pod is removed
    calm_turns: int = 3  # more turns than this in five minutes doubles the wait
    oldest_seconds: float = 15.0  # measurements older than this are not trusted
    stuck_seconds: float = 60.0  # a pod that has not started by then may never start


@dataclass(frozen=True)
class Situation:
    demand: float  # standard requests per second now
    forecast: float | None  # None: no trusted model, so react only
    capacity: float
    headroom: float
    wanted: int  # what the deployment asks for now
    ready: int
    age_seconds: float = 0.0
    complete: bool = True
    room_for: int | None = None  # pods the resource budget still allows in total
    unusual: bool = False
    slow: bool = False  # the latency objective is being missed
    cpu_share: float | None = None  # used share of the CPU limit, per ready pod
    db_waiting: bool = False  # requests queue for the database
    starting_seconds: float = 0.0  # how long the oldest unfinished pod has been starting
    since_change: int = 1_000  # windows since the last change
    recent_needs: Sequence[int] = field(default_factory=tuple)  # earlier `need` values
    turns: int = 0  # changes of direction in five minutes
    manual: int | None = None  # an operator's fixed number


@dataclass(frozen=True)
class Decision:
    action: Action
    replicas: int
    need: int  # what the formula asked for, before any limit
    reasons: tuple[str, ...]


def decide(s: Situation, limits: Limits) -> Decision:
    largest = limits.largest if s.room_for is None else min(limits.largest, s.room_for)
    largest = max(largest, limits.smallest)
    reasons: list[str] = []

    def result(action: Action, replicas: int, need: int, *why: str) -> Decision:
        return Decision(action, replicas, need, (*reasons, *why))

    if s.manual is not None:
        fixed = min(max(s.manual, limits.smallest), largest)
        if fixed != s.manual:
            reasons.append("limited_to_range")
        action = (
            Action.MAINTAIN
            if fixed == s.wanted
            else Action.UP_REACTIVE
            if fixed > s.wanted
            else Action.DOWN
        )
        return result(action, fixed, fixed, "manual_override")

    if s.age_seconds > limits.oldest_seconds:
        return result(Action.REJECT, s.wanted, s.wanted, "measurements_too_old")

    now = replicas_for(s.demand, s.capacity, s.headroom)
    planned = now
    if s.forecast is None:
        reasons.append("no_trusted_forecast")
    else:
        # The larger one: a forecast may add pods, but never argue real demand away.
        planned = max(now, replicas_for(s.forecast, s.capacity, s.headroom))

    # The formula can be wrong, for example when requests became more expensive. Slow answers
    # together with busy processors show that more pods are needed whatever it says.
    if s.slow and (s.cpu_share or 0) > 0.8 and s.ready >= s.wanted and planned <= s.wanted:
        planned = now = s.wanted + max(1, s.wanted // 4)
        reasons.append("slow_and_processors_busy")

    need = max(planned, limits.smallest)
    if need > largest:
        reasons.append("at_maximum")
    target = min(need, largest)

    if target > s.wanted:
        if s.starting_seconds > limits.stuck_seconds:
            return result(Action.DELAY, s.wanted, need, "pods_cannot_start")
        if s.db_waiting and (s.cpu_share or 0) < 0.5:
            # More pods would only add more queues in front of the same database.
            return result(Action.DELAY, s.wanted, need, "database_is_the_limit")
        step = limits.step_up_unusual if s.unusual else limits.step_up
        if target > s.wanted + step:
            reasons.append("step_limited_unusual" if s.unusual else "step_limited")
            target = s.wanted + step
        if now > s.wanted:
            return result(Action.UP_REACTIVE, target, need, "demand")
        return result(Action.UP_PROACTIVE, target, need, "forecast")

    if target < s.wanted:
        if s.wanted > largest:
            return result(Action.DOWN, largest, need, "above_maximum")
        if not s.complete:
            return result(Action.REJECT, s.wanted, need, "measurements_incomplete")
        if s.slow:
            return result(Action.DELAY, s.wanted, need, "still_slow")
        if s.since_change < limits.cooldown:
            return result(Action.DELAY, s.wanted, need, "cooldown")
        wait = limits.wait_down
        if s.turns > limits.calm_turns:
            wait *= 2
            reasons.append("oscillating_so_waiting_longer")
        seen = s.recent_needs[-wait:]
        if len(seen) < wait:
            return result(Action.DELAY, s.wanted, need, "watching_for_lower_demand")
        # The highest need of the whole wait, so one quiet moment removes nothing.
        lasting = max(target, *(min(n, largest) for n in seen))
        if lasting >= s.wanted:
            return result(Action.DELAY, s.wanted, need, "recently_needed")
        return result(
            Action.DOWN, max(lasting, s.wanted - limits.step_down), need, "lower_demand_lasted"
        )

    return result(Action.MAINTAIN, s.wanted, need, "enough_pods")


def turns(changes: Sequence[int]) -> int:
    """How often scaling changed direction. `changes` holds +n and -n, oldest first."""
    signs = [c > 0 for c in changes if c]
    return sum(a != b for a, b in itertools.pairwise(signs))
