"""Sample detected formula changes for a precision check (M2 acceptance).

Picks 40 changes at random (seed 7 by default), stratified by change type, with the context needed to judge
each one: both labels' brand, name, capture date and the NIH link between them. Writes
eval/data/formulation_sample_m2.csv with an empty `verdict` column for the review.
Run: uv run python eval/data/formulation_sample.py
"""

import csv
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

from supsci.config import get_settings

# Usage: formulation_sample.py [seed] [out.csv]
SEED = sys.argv[1] if len(sys.argv) > 1 else "7"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "eval/data/formulation_sample_m2.csv")
PER_TYPE = {"ingredient_added": 12, "ingredient_removed": 12, "amount": 10, "serving": 6}

QUERY = text(
    """
    WITH ranked AS (
        SELECT c.*, row_number() OVER (
            PARTITION BY change_type ORDER BY md5(formulation_change_id || :seed)) AS rn
        FROM core.formulation_change c
    )
    SELECT r.formulation_change_id, r.change_type, r.subject, r.old_value, r.new_value,
           r.product_id, r.from_dsld_id, r.to_dsld_id,
           f.brand_name AS from_brand, f.full_name AS from_name, f.entry_date AS from_date,
           t.brand_name AS to_brand, t.full_name AS to_name, t.entry_date AS to_date,
           (SELECT string_agg(DISTINCT l.link_type, '; ')
              FROM staging.stg_dsld__label_links l
             WHERE (l.from_dsld_id = r.from_dsld_id AND l.to_dsld_id = r.to_dsld_id)
                OR (l.from_dsld_id = r.to_dsld_id AND l.to_dsld_id = r.from_dsld_id)) AS direct_link
    FROM ranked r
    JOIN core.label_version f ON f.dsld_id = r.from_dsld_id AND f.is_current
    JOIN core.label_version t ON t.dsld_id = r.to_dsld_id AND t.is_current
    WHERE r.rn <= :n AND r.change_type = :type
    """
)

engine = create_engine(get_settings().database_url)
rows: list[dict[str, object]] = []
with engine.connect() as conn:
    for change_type, n in PER_TYPE.items():
        for r in conn.execute(QUERY, {"n": n, "type": change_type, "seed": SEED}).mappings():
            rows.append({**r, "verdict": "", "note": ""})
with OUT.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(f"{len(rows)} rows -> {OUT}")
