"""Evaluation datasets: where they live, how they are hashed, which items a split holds.

The frozen (held-out) split is never used for tuning. Its hash (over the held-out items only,
so dev items can still be added) is committed in eval/datasets/frozen_hashes.json; a unit test
fails if a held-out item changes without a new dataset version. Older datasets call the split
"frozen", newer ones "heldout"; both mean the same.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

DATASETS = Path("eval/datasets")
FROZEN_HASHES = DATASETS / "frozen_hashes.json"

SUITE_DATASETS = {
    "rag": "rag_factual_v2.jsonl",
    "retrieval": "retrieval_creatine_v0.jsonl",
}
HELD_OUT = ("frozen", "heldout", "fresh")  # never used for tuning


def load(name: str, root: Path = DATASETS) -> list[dict[str, Any]]:
    text = (root / name).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def file_hash(name: str, root: Path = DATASETS) -> str:
    return hashlib.sha256((root / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def frozen_hash(items: list[dict[str, Any]]) -> str:
    """Hash of the frozen items only, independent of order and of dev items."""
    lines = sorted(
        json.dumps(i, sort_keys=True, ensure_ascii=False) for i in items if i["split"] in HELD_OUT
    )
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def select(items: list[dict[str, Any]], split: str) -> list[dict[str, Any]]:
    """split = dev, heldout, fresh, frozen (older name of heldout) or all."""
    if split == "all":
        return items
    names = {"frozen": ("frozen", "heldout"), "heldout": ("frozen", "heldout")}.get(split, (split,))
    if split not in ("dev", *HELD_OUT):
        raise ValueError(f"unknown split {split!r}")
    return [i for i in items if i["split"] in names]
