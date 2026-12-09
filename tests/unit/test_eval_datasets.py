"""CI guard for the evaluation data (docs/evaluation.md section 2.2).

- The frozen split must not change: its hash is committed in eval/datasets/frozen_hashes.json.
  Changing a frozen item needs a new dataset version and a note in docs/evaluation.md.
- Committed results must have been produced from the dataset as it is now.
"""

import json
from pathlib import Path

import pytest

from supsci.evaluation.datasets import (
    FROZEN_HASHES,
    SUITE_DATASETS,
    file_hash,
    frozen_hash,
    load,
    select,
)

VERDICTS = {
    "Supported",
    "Conditional support",
    "Mixed",
    "Contradicted",
    "Insufficient evidence",
    "Unable to assess",
}


@pytest.mark.parametrize("name", sorted(set(SUITE_DATASETS.values())))
def test_frozen_split_unchanged(name: str) -> None:
    committed = json.loads(FROZEN_HASHES.read_text(encoding="utf-8"))
    assert frozen_hash(load(name)) == committed[name], (
        f"frozen items of {name} changed: make a new dataset version instead"
    )


def test_claims_are_well_formed() -> None:
    items = load(SUITE_DATASETS["verdict"])
    assert len({i["id"] for i in items}) == len(items)
    assert all(i["expected_verdict"] in VERDICTS for i in items)
    assert all(i["split"] in ("dev", "frozen") for i in items)
    # M1 benchmark items were used for prompt tuning: never in the frozen split.
    assert not [i for i in select(items, "frozen") if i["id"].startswith("m1-")]


def test_committed_results_match_dataset() -> None:
    for latest in sorted(Path("eval/results").glob("*/latest-*.json")):
        record = json.loads(latest.read_text(encoding="utf-8"))
        assert record["dataset_hash"] == file_hash(record["dataset"]), (
            f"{latest} was produced from an older {record['dataset']}: re-run the suite"
        )
