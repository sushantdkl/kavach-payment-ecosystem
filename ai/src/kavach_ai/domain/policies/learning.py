"""When to train again, when a new model may take over, and when to stop trusting one."""

from collections.abc import Mapping
from dataclasses import dataclass

from ..statistics.descriptive import mean

EVERY_HOURS = 6.0
ENOUGH_NEW = 1440  # windows: two hours of one service
FEWEST = 720  # below this, a model would only memorise
DEGRADED = 1.5  # live error against the error measured before promotion


def reason_to_train(
    new_windows: int, hours_since: float | None, live_error: float | None, promised: float | None
) -> str | None:
    """The first reason that applies, or None. Without new data there is nothing to learn."""
    if new_windows < FEWEST:
        return None
    if hours_since is None:
        return "first_model"
    if live_error is not None and promised and live_error > DEGRADED * promised:
        return "forecasts_got_worse"
    if new_windows >= ENOUGH_NEW:
        return "enough_new_data"
    if hours_since >= EVERY_HOURS:
        return "scheduled"
    return None


@dataclass(frozen=True)
class Score:
    """Errors on windows that neither model has seen."""

    mae: float
    shortfall_rising: float  # mean shortfall while demand was rising
    by_family: Mapping[str, float]  # MAE by kind of workload


def may_replace(new: Score, old: Score) -> tuple[bool, list[str]]:
    """The promotion rule, fixed before evaluation. Every failed condition is reported."""
    against = []
    if new.mae > 0.97 * old.mae:
        against.append("not_3_percent_better")
    if new.shortfall_rising > old.shortfall_rising:
        against.append("misses_more_of_rising_demand")
    worse = [
        k for k, v in new.by_family.items() if k in old.by_family and v > 1.05 * old.by_family[k]
    ]
    against += [f"worse_on_{family}" for family in sorted(worse)]
    return not against, against


CHECKED = 60  # forecasts compared with what happened: five minutes


def still_trusted(model_errors: list[float], simple_errors: list[float]) -> bool:
    """Whether a model's latest forecasts were at most 20% worse than "the same as now".

    Both lists hold absolute errors for the same moments. With too few, the model stays.
    """
    if len(model_errors) < CHECKED:
        return True
    return mean(model_errors[-CHECKED:]) <= 1.2 * mean(simple_errors[-CHECKED:]) + 0.5
