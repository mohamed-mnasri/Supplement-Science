"""Reciprocal rank fusion (RRF): merge ranked lists without comparing their scores.

Keyword scores and vector distances are on different scales, so they cannot be added. RRF uses
only positions: an item at rank r in a list earns 1 / (k + r), and its fused score is the sum
over the lists it appears in. k = 60 (the value from the original paper) keeps one list's
top item from dominating: rank 1 earns 1/61, rank 2 earns 1/62.
"""

from collections.abc import Hashable, Sequence


def rrf[T: Hashable](rankings: Sequence[Sequence[T]], k: int = 60) -> list[tuple[T, float]]:
    """Fuse ranked lists (best first) into one list of (item, score), best first."""
    scores: dict[T, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda pair: pair[1], reverse=True)
