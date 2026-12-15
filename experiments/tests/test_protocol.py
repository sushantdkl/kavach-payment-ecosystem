from experiments import protocol
from experiments.protocol import Tuned, best_target, static_pods
from experiments.workloads import Plan


def test_the_hpa_is_chosen_by_failures_first_and_price_second():
    found = [Tuned(200, 0.050, 4000), Tuned(250, 0.055, 3000), Tuned(300, 0.2, 2000)]
    assert best_target(found).target == 250


def test_static_pods_cover_95_percent_of_the_seconds():
    plan = Plan("spike", 1, 100, [1.0] * 94 + [5.0] * 6)
    assert static_pods([plan], 10, 10) == 6  # 50 / (10 * 0.9)
    assert static_pods([Plan("spike", 1, 100, [1.0] * 96 + [5.0] * 4)], 10, 10) == 2


def test_tuning_and_judging_never_share_a_plan():
    tuned = {(p.family, p.seed) for p in protocol.tuning_plans()}
    blocks = range(1, protocol.BLOCKS + 1)
    judged = {(f, protocol.FINAL_SEED + b) for f in protocol.FAMILIES for b in blocks}
    assert not tuned & judged


def test_averages_of_single_runs():
    found = protocol.summarise_tuning([(200, 0.0, 10), (200, 0.2, 30), (300, 0.5, 5)])
    assert found == [Tuned(200, 0.1, 20), Tuned(300, 0.5, 5)]
