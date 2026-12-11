"""M3 baseline: rule-based claim extraction vs the LLM, on the 30 reviewed dev claims.

The rule extractor (`supsci.assess.claims.rule_claim`) is scored with the same field scorer as
the M1 benchmark; the LLM figure is the stored claim-v2 result (prompt v4 + post-processing).
Run: uv run python eval/assess/extraction_baseline.py
"""

import json
from pathlib import Path

from supsci.assess.claims import rule_claim
from supsci.llm.bench import Counts, score_fields

CLAIMS = Path("eval/bench/m1_claims.jsonl")
OUT = Path("eval/assess/extraction_baseline_m3.json")


def main() -> None:
    items = [json.loads(line) for line in CLAIMS.read_text(encoding="utf-8").splitlines()]
    per_field: dict[str, Counts] = {}
    total = Counts()
    for item in items:
        for name, c in score_fields(rule_claim(item["text"]), item["gold"]).items():
            per_field.setdefault(name, Counts()).add(c)
            total.add(c)
    result = {
        "items": len(items),
        "rule_based": {
            "field_precision": round(total.precision, 3),
            "field_recall": round(total.recall, 3),
            "field_f1": round(total.f1, 3),
            "per_field_f1": {k: round(v.f1, 3) for k, v in sorted(per_field.items())},
        },
        "llm_reference": "eval/results/m1/claim-v2 (qwen3.5:4b, prompt v4 + post-processing): "
        "field F1 0.895",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
