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


@pytest.mark.parametrize("name", sorted(set(SUITE_DATASETS.values())))
def test_frozen_split_unchanged(name: str) -> None:
    committed = json.loads(FROZEN_HASHES.read_text(encoding="utf-8"))
    assert frozen_hash(load(name)) == committed[name], (
        f"frozen items of {name} changed: make a new dataset version instead"
    )


def test_rag_items_are_well_formed() -> None:
    items = load(SUITE_DATASETS["rag"])
    assert len({i["id"] for i in items}) == len(items)
    assert all(i["split"] in ("dev", "heldout", "fresh") for i in items)
    for i in items:
        assert i["pmcids"] and i["question"].strip()
        if i["answerable"]:
            # Answerable items carry the answer, the verbatim passage and where it is.
            assert i["expected_answer"] and i["supporting_passage"] and i["location"]
        else:
            assert i["kind"] in ("not_stated", "out_of_scope")
    assert select(items, "dev") and select(items, "heldout")


def test_committed_results_match_dataset() -> None:
    for latest in sorted(Path("eval/results").glob("*/latest-*.json")):
        record = json.loads(latest.read_text(encoding="utf-8"))
        assert record["dataset_hash"] == file_hash(record["dataset"]), (
            f"{latest} was produced from an older {record['dataset']}: re-run the suite"
        )
