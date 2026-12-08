import csv
from pathlib import Path

import pytest

from supsci.domain.units import to_mg

SEED = Path(__file__).parents[2] / "dbt" / "seeds" / "units.csv"


@pytest.mark.parametrize(
    ("amount", "unit", "expected"),
    [
        (5, "g", 5000),
        (5, "Gram(s)", 5000),
        (750, "mg", 750),
        (500, "mcg", 0.5),
        (400, "IU", None),
        (10, "Calorie(s)", None),
        (0, "NP", None),
        (None, "mg", None),
    ],
)
def test_to_mg(amount: float | None, unit: str, expected: float | None) -> None:
    assert to_mg(amount, unit) == expected


def test_matches_the_dbt_seed() -> None:
    with SEED.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            expected = float(row["to_mg"]) if row["to_mg"] else None
            assert to_mg(1, row["unit_raw"]) == expected, row["unit_raw"]
