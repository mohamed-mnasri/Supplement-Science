import pytest

from supsci.evaluation.metrics import mean, ndcg_at_k, precision_at_k, recall_at_k, wilson


def test_recall_at_k() -> None:
    rel = {"a": 2, "b": 1, "c": 0, "d": 1}
    assert recall_at_k(["a", "x", "b", "d"], rel, k=2) == pytest.approx(1 / 3)
    assert recall_at_k(["a", "x", "b", "d"], rel, k=4) == 1.0
    assert recall_at_k(["a", "a", "a"], rel, k=3) == pytest.approx(1 / 3)  # duplicates once
    assert recall_at_k(["a", "b"], rel, k=2, threshold=2) == 1.0
    assert recall_at_k(["a"], {"c": 0}, k=5) is None  # nothing relevant: left out


def test_precision_and_ndcg() -> None:
    rel = {"a": 2, "b": 1}
    assert precision_at_k(["a", "x", "b", "y"], rel, k=4) == 0.5
    assert ndcg_at_k(["a", "b"], rel, k=2) == 1.0
    assert ndcg_at_k(["b", "a"], rel, k=2) == pytest.approx(
        (1 + 2 / 1.5849625) / (2 + 1 / 1.5849625)
    )
    assert ndcg_at_k(["x"], {"x": 0}, k=1) is None
    with pytest.raises(ValueError):
        precision_at_k(["a"], rel, k=0)


def test_wilson_and_mean() -> None:
    low, high = wilson(41, 50)
    assert 0.69 < low < 0.70 and 0.90 < high < 0.91
    assert wilson(0, 0) == (0.0, 1.0)
    assert mean([1.0, None, 0.0]) == 0.5
    assert mean([None]) is None
