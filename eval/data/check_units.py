"""M2 acceptance: check unit normalisation on 100 random label ingredients.

For each sampled row of core.label_ingredient, re-reads the label straight from raw.dsld_label
in Python (independently of the dbt SQL), finds the same ingredient line, and recomputes the
amount in mg. Writes a sheet for the hand check and prints the disagreement count.

Run: uv run python eval/data/check_units.py
"""

import csv
import json
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, text

from supsci.config import get_settings

OUT = Path(__file__).parent / "unit_check_m2.csv"
TO_MG = {"mg": 1.0, "Gram(s)": 1000.0, "g": 1000.0, "mcg": 0.001}


def find_row(payload: dict[str, Any], row_order: int, nested_order: int | None) -> dict[str, Any]:
    row = payload["ingredientRows"][row_order - 1]
    return row["nestedRows"][nested_order - 1] if nested_order else row


def expected_mg(row: dict[str, Any]) -> tuple[str, float | None]:
    quantities = sorted(row.get("quantity") or [], key=lambda q: q.get("servingSizeOrder") or 1)
    if not quantities:
        return "no quantity", None
    q = quantities[0]
    label = f"{q.get('operator')} {q.get('quantity')} {q.get('unit')}"
    if q.get("operator") != "=" or q.get("unit") not in TO_MG:
        return label, None
    return label, float(q["quantity"]) * TO_MG[q["unit"]]


def main() -> None:
    engine = create_engine(get_settings().database_url)
    with engine.connect() as conn:
        conn.execute(text("SELECT setseed(0.42)"))
        sample = conn.execute(
            text(
                "SELECT i.ingredient_row_id, i.dsld_id, i.row_order, i.nested_order, "
                "i.ingredient_name, i.amount_mg, i.unit_kind, r.payload "
                "FROM core.label_ingredient i JOIN raw.dsld_label r ON r.raw_id = i.label_version_id "
                "ORDER BY random() LIMIT 100"
            )
        ).all()
    rows, errors = [], 0
    for s in sample:
        payload = s.payload if isinstance(s.payload, dict) else json.loads(s.payload)
        raw_row = find_row(payload, s.row_order, s.nested_order)
        label, mg = expected_mg(raw_row)
        model_mg = float(s.amount_mg) if s.amount_mg is not None else None
        name_ok = raw_row.get("name", "").strip() == s.ingredient_name
        agree = name_ok and (
            (mg is None and model_mg is None)
            or (mg is not None and model_mg is not None and abs(mg - model_mg) < 1e-6)
        )
        errors += not agree
        rows.append(
            {
                "dsld_id": s.dsld_id,
                "ingredient": s.ingredient_name,
                "label_says": label,
                "unit_kind": s.unit_kind,
                "model_amount_mg": model_mg,
                "recomputed_mg": mg,
                "agree": agree,
            }
        )
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    converted = sum(r["model_amount_mg"] is not None for r in rows)
    print(json.dumps({"checked": len(rows), "converted_to_mg": converted, "disagreements": errors}))


if __name__ == "__main__":
    main()
