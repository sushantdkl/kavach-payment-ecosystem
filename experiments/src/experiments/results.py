"""Writes the tables of the comparison from exported runs: python -m experiments.results DATA OUT

Every number in the output is calculated here from runs.json, so the report cannot drift away from
the measurements. Export it first with: python scripts/campaign.py export
"""

import json
import sys
from collections import defaultdict
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from kavach_ai.domain.statistics.descriptive import mean

from .analysis import compare, holm

Run = dict[str, Any]
MEASURES: dict[str, tuple[str, Callable[[dict], float]]] = {
    "failed": ("Windows failed, %", lambda r: 100 * r["windows_failed"] / r["windows"]),
    "pods": ("Pod-seconds", lambda r: r["pod_seconds"]),
    "p95": ("P95, ms", lambda r: r["p95_ms"]),
    "p99": ("P99, ms", lambda r: r["p99_ms"]),
    "slow": ("Slow requests, %", lambda r: 100 * r["over_objective_share"]),
    "scalings": ("Scalings", lambda r: r["scalings"]),
}


def measured(runs: Sequence[Run], service: str, stages: Sequence[str]) -> dict[str, dict]:
    """strategy -> measure -> "block-family" -> value. Valid runs only, one per plan."""
    found: dict[str, dict] = defaultdict(lambda: defaultdict(dict))
    for run in runs:
        if run["valid"] and run["plan"].get("stage") in stages and service in run["result"]:
            key = f"{run['plan']['block']}-{run['family']}"
            for measure, (_, value) in MEASURES.items():
                found[run["strategy"]][measure][key] = value(run["result"][service])
    return found


def table(header: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(str(c) for c in line) + " |" for line in lines)


def number(value: float) -> str:
    return f"{value:,.0f}" if abs(value) >= 100 else f"{value:.2f}"


def overview(found: dict[str, dict]) -> str:
    rows = [
        [f"`{s}`", len(m["failed"]), *(number(mean(list(m[k].values()))) for k in MEASURES)]
        for s, m in sorted(found.items())
    ]
    return table(["Strategy", "Runs", *(name for name, _ in MEASURES.values())], rows)


def by_family(found: dict[str, dict], measure: str) -> str:
    families = sorted({key.split("-", 1)[1] for m in found.values() for key in m[measure]})
    rows = []
    for family in families:
        cells = []
        for strategy in sorted(found):
            values = [v for k, v in found[strategy][measure].items() if k.endswith(f"-{family}")]
            cells.append(number(mean(values)) if values else "n/a")
        rows.append([family.replace("_", " "), *cells])
    return table(["Demand", *(f"`{s}`" for s in sorted(found))], rows)


def answers(found: dict[str, dict[str, dict]], kavach: str = "kavach-full") -> str:
    """The questions of the protocol: Kavach against each rival, for each service."""
    asked = {
        (service, rival): compare(m[kavach]["failed"], m[rival]["failed"])
        for service, m in found.items()
        if kavach in m
        for rival in sorted(m)
        if rival != kavach and set(m[rival]["failed"]) & set(m[kavach]["failed"])
    }
    corrected = holm({f"{s} {r}": c.p for (s, r), c in asked.items()})
    rows = []
    for (service, rival), c in asked.items():
        m = found[service]
        pods = compare(m[kavach]["pods"], m[rival]["pods"])
        p = corrected[f"{service} {rival}"]
        rows.append(
            [
                service,
                f"`{rival}`",
                c.pairs,
                f"{c.difference:+.2f} ({c.low:+.2f} to {c.high:+.2f})",
                f"{c.wins} / {c.ties} / {c.pairs - c.wins - c.ties}",
                f"{c.effect:+.2f}",
                "< 0.001" if p < 0.001 else f"{p:.3f}",
                f"{pods.difference:+,.0f} ({pods.low:+,.0f} to {pods.high:+,.0f})",
            ]
        )
    header = [
        "Service", "Kavach against", "Pairs", "Failed windows, points (95% interval)",
        "Better / equal / worse", "Effect", "p, Holm", "Pod-seconds (95% interval)",
    ]  # fmt: skip
    return table(header, rows)


def validity(runs: Sequence[Run]) -> str:
    """How many attempts were thrown away. Very different numbers would hint at unfairness."""
    counts: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    for run in runs:
        if run["family"] != "pause":
            counts[(run["purpose"], run["strategy"])][0 if run["valid"] else 1] += 1
    return table(
        ["Purpose", "Strategy", "Valid", "Not valid"],
        [[p, f"`{s}`", good, bad] for (p, s), (good, bad) in sorted(counts.items())],
    )


def write(runs: Sequence[Run]) -> str:
    parts = ["# Results of the comparison", "", "Written by `experiments.results`. Do not edit."]
    main = {}
    for service in ("backend-auth", "backend-payments"):
        found = measured(runs, service, ("compare",))
        if not found:
            continue
        main[service] = found
        parts += ["", f"## {service}", "", overview(found)]
        parts += ["", "Windows failed, %, by kind of demand:", "", by_family(found, "failed")]
        parts += ["", "Pod-seconds by kind of demand:", "", by_family(found, "pods")]
    if main:
        parts += ["", "## The questions of the protocol", "", "Below zero: Kavach was lower."]
        parts += ["", answers(main)]
    pieces = measured(runs, "backend-auth", ("compare", "components"))
    pieces = {s: m for s, m in pieces.items() if s.startswith("kavach-")}
    if len(pieces) > 1:
        plans = set.intersection(*(set(m["failed"]) for m in pieces.values()))
        same = {
            s: {k: {p: v for p, v in values.items() if p in plans} for k, values in m.items()}
            for s, m in pieces.items()
        }
        parts += ["", "## The parts of Kavach, on the same plans", "", overview(same)]
    parts += ["", "## All runs", "", validity(runs), ""]
    return "\n".join(parts)


if __name__ == "__main__":
    data, out = map(Path, sys.argv[1:3])
    out.write_text(write(json.loads((data / "runs.json").read_text(encoding="utf-8"))), "utf-8")
    print(f"wrote {out}")
