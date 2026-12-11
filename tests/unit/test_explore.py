"""Comparison rules that need no database."""

from supsci.explore import _per_day  # pyright: ignore[reportPrivateUsage]


def test_per_day_only_when_label_states_max_servings() -> None:
    assert _per_day(5000.0, 2) == 10000.0
    assert _per_day(5000.0, None) is None  # never inferred
    assert _per_day(None, 2) is None
