"""Turns stored windows into training examples without letting the future leak into the past."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise
from typing import Any

from ..domain import features
from ..domain.entities import Window

LONGEST_STEP = timedelta(seconds=1.5 * features.STEP_SECONDS)
PARTS = (("train", 0.70), ("validate", 0.85), ("test", 1.0))


@dataclass(frozen=True)
class Example:
    at: datetime
    family: str
    row: list[float]
    target: float
    now: float
    scale: float
    recent: tuple[float, ...]  # the last minute, for the simple forecasts
    actual: float

    @property
    def rising(self) -> bool:
        return self.actual > 1.1 * self.now + 1


def episodes(records: Sequence[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Groups that must stay together: a run, or half an hour of ordinary operation."""
    groups: dict[Any, list] = {}
    for record in records:
        at = record["window"].ended_at
        key = record["run"] or (at.date(), at.hour, at.minute // 30)
        groups.setdefault(key, []).append(record)
    return sorted(groups.values(), key=lambda g: g[0]["window"].ended_at)


def split(records: Sequence[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Oldest episodes for training, the next for choosing, the newest for testing."""
    parts: dict[str, list] = {name: [] for name, _ in PARTS}
    done = 0
    for episode in episodes(records):
        middle = (done + len(episode) / 2) / len(records)
        name = next(n for n, end in PARTS if middle <= end)
        parts[name] += episode
        done += len(episode)
    return parts


def missing_families(made: dict[str, list[Example]]) -> dict[str, list[str]]:
    """Families absent from a part. A model cannot be judged on what it never met.

    Counted on examples, not on windows: a stretch too short to give one example neither teaches
    nor judges anything, so it cannot make its family "missing" elsewhere. Fifty seconds of
    preparation traffic once made every model of a 16-hour collection "lack" a family.
    """
    found = {name: {e.family for e in examples} for name, examples in made.items()}
    everything = set().union(*found.values())
    return {name: sorted(everything - families) for name, families in found.items()}


def stretches(records: Sequence[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Cuts wherever measurements are missing, so "12 windows ago" is always one minute ago."""
    if not records:
        return []
    result = [[records[0]]]
    for before, record in pairwise(records):
        if record["window"].ended_at - before["window"].ended_at > LONGEST_STEP:
            result.append([])
        result[-1].append(record)
    return result


def examples(records: Sequence[dict[str, Any]], horizon: int) -> list[Example]:
    """Built inside one part only. History and target of an example never reach another part."""
    made = []
    for stretch in stretches(records):
        windows: list[Window] = [r["window"] for r in stretch]
        for end in range(features.NEEDED, len(windows) - horizon + 1):
            history = windows[end - features.NEEDED : end]
            row = features.build(history)
            actual = windows[end - 1 + horizon].load
            assert row is not None  # noqa: S101 - the history has the needed length
            made.append(
                Example(
                    at=history[-1].ended_at,
                    family=stretch[end - 1]["family"],
                    row=row,
                    target=features.target(history, actual),
                    now=history[-1].load,
                    scale=features.scale_of(history),
                    recent=tuple(w.load for w in history[-features.SHORT :]),
                    actual=actual,
                )
            )
    return made
