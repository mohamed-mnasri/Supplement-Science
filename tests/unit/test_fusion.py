import pytest

from supsci.retrieval.fusion import rrf


def test_item_in_both_lists_beats_top_of_one() -> None:
    fused = dict(rrf([["a", "b", "c"], ["c", "d", "a"]], k=60))
    # a: 1/61 + 1/63, c: 1/63 + 1/61 -> tied; b and d each only at rank 2 of one list
    assert fused["a"] == pytest.approx(1 / 61 + 1 / 63)
    assert fused["a"] == pytest.approx(fused["c"])
    assert fused["a"] > fused["b"]
    assert fused["b"] == pytest.approx(fused["d"])  # both rank 2 in one list


def test_order_and_empty_lists() -> None:
    assert [item for item, _ in rrf([[1, 2, 3]])] == [1, 2, 3]
    assert rrf([[], []]) == []
