"""Retrieval and rate metrics used by every evaluation suite (docs/evaluation.md section 3).

All functions are pure: ranked ids in, numbers out. Relevance is graded (0, 1, 2); anything
at or above `threshold` counts as relevant for recall and precision.
"""

import math
from collections.abc import Mapping, Sequence


def recall_at_k(
    ranked: Sequence[str], relevance: Mapping[str, int], k: int, threshold: int = 1
) -> float | None:
    """Share of the relevant items that appear in the first k results.

    Duplicates in `ranked` count once. Returns None when nothing is relevant, so a question with
    no relevant items is left out of the average instead of counting as 0 or 1.
    """
    relevant = {i for i, grade in relevance.items() if grade >= threshold}
    if not relevant:
        return None
    found = set(ranked[:k]) & relevant
    return len(found) / len(relevant)


def precision_at_k(
    ranked: Sequence[str], relevance: Mapping[str, int], k: int, threshold: int = 1
) -> float:
    """Share of the first k results that are relevant (unjudged results count as not relevant)."""
    if k <= 0:
        raise ValueError("k must be positive")
    return sum(1 for i in ranked[:k] if relevance.get(i, 0) >= threshold) / k


def ndcg_at_k(ranked: Sequence[str], relevance: Mapping[str, int], k: int) -> float | None:
    """Normalised discounted cumulative gain with graded relevance (gain = grade)."""
    gains = [relevance.get(i, 0) for i in ranked[:k]]
    ideal = sorted(relevance.values(), reverse=True)[:k]
    idcg = sum(g / math.log2(r + 2) for r, g in enumerate(ideal))
    if idcg == 0:
        return None
    return sum(g / math.log2(r + 2) for r, g in enumerate(gains)) / idcg


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a rate; (0, 1) when n = 0."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def mean(values: Sequence[float | None]) -> float | None:
    """Mean of the values that are not None; None if there are none."""
    kept = [v for v in values if v is not None]
    return sum(kept) / len(kept) if kept else None
