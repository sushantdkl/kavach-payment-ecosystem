from experiments.results import answers, measured, overview, write


def run(block, strategy, failed, pods, valid=True, stage="compare"):
    return {
        "name": f"{stage}-{block}-{strategy}", "purpose": "comparison", "family": "spike",
        "strategy": strategy, "valid": valid, "plan": {"block": block, "stage": stage},
        "result": {
            "backend-auth": {
                "windows_failed": failed, "windows": 100, "pod_seconds": pods, "p95_ms": 100.0,
                "p99_ms": 200.0, "over_objective_share": 0.01, "scalings": 2,
            }
        },
    }  # fmt: skip


RUNS = [
    *(run(b, "hpa-300", 10 + b, 1000) for b in range(1, 6)),
    *(run(b, "kavach-full", 5 + b, 1200) for b in range(1, 6)),
    run(6, "kavach-full", 99, 9999, valid=False),
]


def test_invalid_runs_are_counted_but_not_used():
    found = measured(RUNS, "backend-auth", ("compare",))
    assert len(found["kavach-full"]["failed"]) == 5
    assert "9,999" not in overview(found)
    assert "| comparison | `kavach-full` | 5 | 1 |" in write(RUNS)


def test_the_difference_is_paired_and_both_sides_are_shown():
    text = answers({"backend-auth": measured(RUNS, "backend-auth", ("compare",))})
    assert "-5.00 (-5.00 to -5.00)" in text
    assert "5 / 0 / 0" in text and "0.062" in text and "+200" in text
