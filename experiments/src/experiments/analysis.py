"""How runs are compared. Written before the comparison ran, see docs/experiments/protocol.md.

The unit is a run, never a request: requests of one run share its conditions, so they are not
independent. Strategies met the same plan inside a block, so their differences are paired.
"""

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import product
from statistics import median

from kavach_ai.domain.statistics.descriptive import mean
from kavach_ai.domain.statistics.percentiles import nearest_rank


@dataclass(frozen=True)
class Comparison:
    pairs: int
    difference: float  # mean of (a - b); below 0: a was lower
    low: float  # 95% interval
    high: float
    p: float
    wins: int  # pairs in which a was lower
    ties: int
    effect: float  # rank-biserial correlation, -1 to 1


def bootstrap(values: Sequence[float], rounds: int = 10_000, seed: int = 1) -> tuple[float, float]:
    """95% interval of the mean: resample with replacement, many times."""
    r = random.Random(seed)
    means = sorted(mean(r.choices(values, k=len(values))) for _ in range(rounds))
    return nearest_rank(means, 2.5), nearest_rank(means, 97.5)


def signed_ranks(differences: Sequence[float]) -> tuple[list[float], list[bool]]:
    """Ranks of the sizes, equal sizes sharing their mean rank, and whether each is above 0.
    Differences of exactly 0 say nothing about direction and are left out."""
    kept = [d for d in differences if d]
    order = sorted(range(len(kept)), key=lambda i: abs(kept[i]))
    ranks = [0.0] * len(kept)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and abs(kept[order[j + 1]]) == abs(kept[order[i]]):
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks, [d > 0 for d in kept]


def wilcoxon(differences: Sequence[float], seed: int = 1) -> tuple[float, float]:
    """Two-sided p-value of the Wilcoxon signed-rank test, and the rank-biserial correlation.

    If the strategies were equal, every difference could as well have had the other sign. The
    p-value is the share of all sign patterns that are at least as one-sided as what was seen. Up
    to 16 pairs all patterns are counted; above that, 100,000 random ones.
    """
    ranks, positive = signed_ranks(differences)
    if not ranks:
        return 1.0, 0.0
    total = sum(ranks)
    seen = sum(r for r, up in zip(ranks, positive, strict=True) if up)
    distance = abs(seen - total / 2)
    if len(ranks) <= 16:
        patterns = product((0, 1), repeat=len(ranks))
        sums = [sum(r for r, up in zip(ranks, signs, strict=True) if up) for signs in patterns]
        extreme = sum(abs(s - total / 2) >= distance - 1e-9 for s in sums) / len(sums)
    else:
        r = random.Random(seed)
        rounds = 100_000
        hits = sum(
            abs(sum(rank for rank in ranks if r.random() < 0.5) - total / 2) >= distance - 1e-9
            for _ in range(rounds)
        )
        extreme = (hits + 1) / (rounds + 1)
    return min(extreme, 1.0), 2 * seen / total - 1


def holm(p_values: Mapping[str, float]) -> dict[str, float]:
    """Corrects for asking several questions at once (Holm, 1979). Never smaller than before."""
    ordered = sorted(p_values.items(), key=lambda item: item[1])
    corrected, largest = {}, 0.0
    for i, (name, p) in enumerate(ordered):
        largest = max(largest, min(p * (len(ordered) - i), 1.0))
        corrected[name] = largest
    return corrected


def compare(a: Mapping[str, float], b: Mapping[str, float]) -> Comparison:
    """Both map a block to one value. Only blocks in which both runs were valid are used."""
    blocks = sorted(a.keys() & b.keys())
    if not blocks:
        raise ValueError("no block holds both strategies")
    differences = [a[k] - b[k] for k in blocks]
    low, high = bootstrap(differences)
    p, effect = wilcoxon(differences)
    return Comparison(
        pairs=len(blocks),
        difference=mean(differences),
        low=low,
        high=high,
        p=p,
        wins=sum(d < 0 for d in differences),
        ties=sum(d == 0 for d in differences),
        effect=effect,
    )


def describe(values: Sequence[float]) -> dict[str, float]:
    return {
        "n": len(values),
        "median": median(values),
        "mean": mean(values),
        "min": min(values),
        "max": max(values),
    }
