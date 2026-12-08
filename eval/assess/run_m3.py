"""M3 acceptance run: 20 creatine label claims end to end, plus the "LLM without rules" baseline.

For each claim (the first 20 DSLD-sourced dev claims, checked against their own label):
- the full pipeline (LLM extraction, hybrid support + counter retrieval, stance with quote
  check, decision table, checked explanation);
- the baseline: the same model reads the same passages and picks a verdict itself, no rules.
Writes eval/assess/m3_end_to_end.json (every result with its trace) and prints a summary:
verdict counts, quotes rejected, explanations that failed the number check, and how often the
model's own verdict agrees with the rules.
Run: uv run python eval/assess/run_m3.py [--num-gpu 18]
"""

import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import create_engine

from supsci.assess.pipeline import assess
from supsci.config import get_settings
from supsci.llm.ollama import chat

CLAIMS = Path("eval/bench/m1_claims.jsonl")
OUT = Path("eval/assess/m3_end_to_end.json")
VERDICTS = Literal[
    "Supported",
    "Conditional support",
    "Mixed",
    "Contradicted",
    "Insufficient evidence",
    "Unable to assess",
]


class Direct(BaseModel):
    verdict: VERDICTS


DIRECT_SYSTEM = """You judge a supplement claim from research passages. Pick one verdict:
Supported, Conditional support, Mixed, Contradicted, Insufficient evidence, Unable to assess.
Answer with JSON only."""


def main() -> None:
    num_gpu = int(sys.argv[sys.argv.index("--num-gpu") + 1]) if "--num-gpu" in sys.argv else None
    items = [json.loads(x) for x in CLAIMS.read_text(encoding="utf-8").splitlines()]
    items = [i for i in items if i.get("dsld_id")][:20]
    engine = create_engine(get_settings().database_url)
    results = []
    with engine.connect() as conn:
        for n, item in enumerate(items, 1):
            start = time.perf_counter()
            a = assess(conn, item["text"], dsld_id=item["dsld_id"], num_gpu=num_gpu)
            passages = "\n\n".join(f"- {p['quote'] or p['section']}" for p in a.passages)
            direct = chat(
                "qwen3.5:4b",
                DIRECT_SYSTEM,
                f"Claim: {item['text']}\n\nPassages:\n{passages or '(none found)'}",
                schema=Direct.model_json_schema(),
                num_gpu=num_gpu,
            )
            row = a.to_dict() | {
                "id": item["id"],
                "seconds": round(time.perf_counter() - start, 1),
                "direct_llm_verdict": Direct.model_validate_json(direct.content).verdict,
            }
            results.append(row)
            print(
                f"{n}/20 {item['id']}: {a.verdict} ({a.rule}) | LLM alone: "
                f"{row['direct_llm_verdict']}",
                flush=True,
            )

    passages = [p for r in results for p in r["passages"]]
    summary = {
        "claims": len(results),
        "verdicts": Counter(r["verdict"] for r in results),
        "rules": Counter(r["rule"] for r in results),
        "with_rule_trace": sum(bool(r["rule"]) for r in results),
        "with_label_version": sum(bool(r["label"]) for r in results),
        "passages_labelled": len(passages),
        "quotes_rejected": sum(
            1
            for p in passages
            if p["raw_stance"] in ("supports", "contradicts") and not p["quote_ok"]
        ),
        "explanations_failed_number_check": sum(not r["explanation_checked"] for r in results),
        "direct_llm_agrees_with_rules": sum(
            r["direct_llm_verdict"] == r["verdict"] for r in results
        ),
        "direct_llm_verdicts": Counter(r["direct_llm_verdict"] for r in results),
        "median_seconds": sorted(r["seconds"] for r in results)[len(results) // 2],
    }
    OUT.write_text(
        json.dumps({"summary": summary, "results": results}, indent=2, default=str),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
