"""Label amounts to milligrams, in Python (mirrors dbt/seeds/units.csv).

The dbt models do this conversion in SQL for the stored tables; this function does the same for
code that works on a single amount (tests and one-off scripts). A test keeps both in step with the
seed file, so a unit added there must give the same answer here.
"""

MG_PER_UNIT = {"mg": 1.0, "Gram(s)": 1000.0, "g": 1000.0, "mcg": 0.001}


def to_mg(amount: float | None, unit: str | None) -> float | None:
    """Amount in mg, or None when it is not a mass (IU, calories, equivalents, not provided)."""
    if amount is None or unit is None:
        return None
    factor = MG_PER_UNIT.get(unit.strip())
    return None if factor is None else amount * factor
