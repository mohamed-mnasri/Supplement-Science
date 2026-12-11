"""Extra verdict metrics from a stored confusion matrix: 3-class accuracy, macro F1, false
Contradicted. Usage: python eval/extra_scores.py eval/results/verdict/latest-dev.json"""

import json
import sys
from pathlib import Path

GROUP = {
    "Supported": "support",
    "Conditional support": "support",
    "Mixed": "against",
    "Contradicted": "against",
    "Insufficient evidence": "unknown",
    "Unable to assess": "unknown",
}


def extra(confusion: dict[str, dict[str, int]]) -> dict[str, object]:
    labels = sorted(set(confusion) | {p for row in confusion.values() for p in row})
    n = sum(sum(row.values()) for row in confusion.values())
    three = sum(
        c for e, row in confusion.items() for p, c in row.items() if GROUP.get(p) == GROUP[e]
    )
    f1s = []
    for lab in labels:
        tp = confusion.get(lab, {}).get(lab, 0)
        pred = sum(row.get(lab, 0) for row in confusion.values())
        true = sum(confusion.get(lab, {}).values())
        prec = tp / pred if pred else 0.0
        rec = tp / true if true else 0.0
        f1s.append(2 * prec * rec / (prec + rec) if prec + rec else 0.0)
    false_contra = sum(
        row.get("Contradicted", 0) for e, row in confusion.items() if e != "Contradicted"
    )
    return {
        "three_class": f"{three}/{n}",
        "macro_f1": round(sum(f1s) / len(f1s), 3),
        "false_contradicted": false_contra,
    }


if __name__ == "__main__":
    for path in sys.argv[1:]:
        scores = json.loads(Path(path).read_text(encoding="utf-8"))["scores"]
        print(path, scores["verdict_accuracy"]["count"], extra(scores["confusion"]))
