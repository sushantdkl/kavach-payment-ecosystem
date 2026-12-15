import random

import pytest
from scipy import stats

from experiments.analysis import bootstrap, compare, holm, wilcoxon


@pytest.mark.parametrize("count", [5, 8, 12, 25])
def test_wilcoxon_equals_scipys(count):
    r = random.Random(count)
    differences = [r.gauss(0.6, 1) for _ in range(count)]
    ours, _ = wilcoxon(differences)
    theirs = stats.wilcoxon(differences, mode="exact").pvalue
    assert ours == pytest.approx(theirs, abs=1e-9 if count <= 16 else 0.005)


def test_five_pairs_cannot_reach_five_percent():
    """Known before the study, see the protocol: this is why blocks are pooled."""
    assert wilcoxon([-5, -4, -3, -2, -1]) == (0.0625, -1.0)


def test_no_difference_is_no_evidence():
    assert wilcoxon([0, 0, 0]) == (1.0, 0.0)


def test_interval_holds_the_mean_about_as_often_as_it_says():
    r = random.Random(3)
    held = 0
    for i in range(200):
        low, high = bootstrap([r.gauss(10, 2) for _ in range(25)], rounds=600, seed=i)
        held += low <= 10 <= high
    assert 0.88 <= held / 200 <= 0.99


def test_holm_by_hand():
    found = holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert found == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})


def test_only_complete_blocks_are_compared():
    found = compare({"1": 1.0, "2": 2.0, "3": 9.0}, {"1": 2.0, "2": 4.0, "4": 0.0})
    assert (found.pairs, found.difference, found.wins, found.ties) == (2, -1.5, 2, 0)
