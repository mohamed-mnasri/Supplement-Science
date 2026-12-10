"""`supsci evaluate --suite <name>`: run one evaluation suite and store its scores.

Suites (docs/evaluation.md section 3):
- extraction: LLM claim compiler vs the reviewed structured fields (and the rule baseline).
- retrieval: full-text, dense and hybrid search vs judged articles per question.
- verdict: the full pipeline per claim vs the expected verdict.

Each run writes eval/results/<suite>/<date>-<commit>-<split>.json and latest-<split>.json, and,
when the database has the eval tables, a row in eval.run with one eval.item_result per item.
Scores carry their counts and a 95% Wilson interval; ai_drafted labels are reported as
provisional until reviewed.
"""

import json
import subprocess
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from supsci.evaluation.datasets import SUITE_DATASETS, file_hash, load, select
from supsci.evaluation.metrics import mean, ndcg_at_k, precision_at_k, recall_at_k, wilson

RESULTS = Path("eval/results")
ABSTAIN = {"Insufficient evidence", "Unable to assess"}
SUITE_VERSION = "m4-v1"


def _commit() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout.strip()


def _rate(hits: int, n: int) -> dict[str, Any]:
    low, high = wilson(hits, n)
    return {
        "value": round(hits / n, 3) if n else None,
        "count": f"{hits}/{n}",
        "ci95": [round(low, 3), round(high, 3)],
    }


def _round(v: float | None) -> float | None:
    return None if v is None else round(v, 3)


# ---------------------------------------------------------------- extraction


def run_extraction(
    items: list[dict[str, Any]], num_gpu: int | None, progress: Callable[[str], None]
) -> tuple[dict[str, Any], dict[str, Any], dict[str, str]]:
    from supsci.assess.claims import MODEL, compile_claim, rule_claim
    from supsci.llm.bench import Counts, score_fields

    scored = [i for i in items if i.get("fields")]
    per_item: dict[str, Any] = {}
    totals = {"llm": Counts(), "rules": Counts()}
    fields: dict[str, Counts] = {}
    for n, item in enumerate(scored, 1):
        pred = compile_claim(item["text"], model=MODEL, num_gpu=num_gpu)
        llm = score_fields(pred, item["fields"])
        rules = score_fields(rule_claim(item["text"]), item["fields"])
        for name, c in llm.items():
            totals["llm"].add(c)
            fields.setdefault(name, Counts()).add(c)
        for c in rules.values():
            totals["rules"].add(c)
        per_item[item["id"]] = {"predicted": pred}
        progress(f"extraction {n}/{len(scored)}")
    scores: dict[str, Any] = {
        system: {
            "field_precision": _round(c.precision),
            "field_recall": _round(c.recall),
            "field_f1": _round(c.f1),
            "tp_fp_fn": [c.tp, c.fp, c.fn],
        }
        for system, c in totals.items()
    }
    scores["llm_per_field_f1"] = {k: _round(v.f1) for k, v in sorted(fields.items())}
    scores["items"] = len(scored)
    return scores, per_item, {"model": MODEL}


# ----------------------------------------------------------------- retrieval


def run_retrieval(
    engine: Engine, items: list[dict[str, Any]], progress: Callable[[str], None]
) -> tuple[dict[str, Any], dict[str, Any], dict[str, str]]:
    from supsci.llm.ollama import embed
    from supsci.retrieval.search import EMBED_MODEL, search

    modes = ("fulltext", "dense", "hybrid")
    per_item: dict[str, Any] = {}
    collected: dict[str, dict[str, list[float | None]]] = {
        m: {"recall_at_5": [], "recall_at_10": [], "precision_at_10": [], "ndcg_at_10": []}
        for m in modes
    }
    unjudged: Counter[str] = Counter()
    with engine.connect() as conn:
        for n, item in enumerate(items, 1):
            rel: dict[str, int] = item["judgements"]
            vector = embed(EMBED_MODEL, [item["query"]])[0]
            per_item[item["id"]] = {}
            for mode in modes:
                hits = search(
                    conn,
                    item["query"],
                    k=10,
                    mode=mode,
                    vector=vector,
                    ingredient=item.get("ingredient"),
                )
                # Article-level judgements: rank articles by their first passage.
                ranked = list(dict.fromkeys(h.pmcid for h in hits))
                passages = [h.pmcid for h in hits]
                unjudged[mode] += sum(1 for p in ranked if p not in rel)
                collected[mode]["recall_at_5"].append(recall_at_k(ranked, rel, 5))
                collected[mode]["recall_at_10"].append(recall_at_k(ranked, rel, 10))
                collected[mode]["precision_at_10"].append(precision_at_k(passages, rel, 10))
                collected[mode]["ndcg_at_10"].append(ndcg_at_k(passages, rel, 10))
                per_item[item["id"]][mode] = passages
            progress(f"retrieval {n}/{len(items)}")
    scores: dict[str, Any] = {
        mode: {name: _round(mean(vals)) for name, vals in metrics.items()}
        | {"unjudged_articles": unjudged[mode]}
        for mode, metrics in collected.items()
    }
    scores["queries"] = len(items)
    scores["grain"] = "article"
    return scores, per_item, {"embedding": EMBED_MODEL}


# ------------------------------------------------------------------- verdict


def run_verdict(
    engine: Engine,
    items: list[dict[str, Any]],
    num_gpu: int | None,
    progress: Callable[[str], None],
    explain: bool = True,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, str]]:
    from supsci.assess.claims import MODEL
    from supsci.assess.pipeline import assess

    per_item: dict[str, Any] = {}
    versions: dict[str, str] = {}
    with engine.connect() as conn:
        for n, item in enumerate(items, 1):
            try:
                a = assess(
                    conn,
                    item["text"],
                    dsld_id=item.get("dsld_id"),
                    num_gpu=num_gpu,
                    explain=explain,
                )
            except Exception as exc:
                conn.rollback()
                per_item[item["id"]] = {
                    "expected": item["expected_verdict"],
                    "verdict": "error",
                    "rule": "",
                    "error": repr(exc)[:300],
                    "explanation_checked": False,
                    "passages": [],
                }
                progress(f"verdict {n}/{len(items)}: {item['id']} ERROR {exc!r}")
                continue
            versions = a.versions
            per_item[item["id"]] = {
                "expected": item["expected_verdict"],
                "verdict": a.verdict,
                "rule": a.rule,
                "supporting": a.supporting,
                "contradicting": a.contradicting,
                "codes": a.codes,
                "parts": a.parts,
                "explanation_checked": a.explanation_checked,
                "passages": [
                    {
                        k: p.get(k)
                        for k in (
                            "pmcid",
                            "chunk_id",
                            "query",
                            "raw_stance",
                            "first_stance",
                            "stance",
                            "quote_ok",
                            "human",
                            "quote",
                            "review",
                            "pooled",
                            "finding",
                            "role",
                            "reason",
                            "families",
                            "counted",
                        )
                    }
                    for p in a.passages
                ],
            }
            progress(
                f"verdict {n}/{len(items)}: {item['id']} {a.verdict} "
                f"(expected {item['expected_verdict']})"
            )
    scores = verdict_scores(per_item)
    return scores, per_item, versions | {"model": MODEL}


def verdict_scores(per_item: dict[str, Any]) -> dict[str, Any]:
    rows = list(per_item.values())
    n = len(rows)
    correct = sum(r["verdict"] == r["expected"] for r in rows)
    confusion: dict[str, dict[str, int]] = {}
    for r in rows:
        confusion.setdefault(r["expected"], {}).setdefault(r["verdict"], 0)
        confusion[r["expected"]][r["verdict"]] += 1
    abstained = [r for r in rows if r["verdict"] in ABSTAIN]
    should = [r for r in rows if r["expected"] in ABSTAIN]
    claimed = [
        p for r in rows for p in r["passages"] if p["raw_stance"] in ("supports", "contradicts")
    ]
    return {
        "items": n,
        "verdict_accuracy": _rate(correct, n),
        "abstention_precision": _rate(
            sum(r["expected"] in ABSTAIN for r in abstained), len(abstained)
        ),
        "abstention_recall": _rate(sum(r["verdict"] in ABSTAIN for r in should), len(should)),
        "citation_correctness": _rate(sum(p["quote_ok"] for p in claimed), len(claimed)),
        "numeric_consistency": _rate(sum(r["explanation_checked"] for r in rows), n),
        "confusion": confusion,
    }


# ---------------------------------------------------------------------- run


def run_suite(
    engine: Engine,
    suite: str,
    split: str = "dev",
    num_gpu: int | None = 18,
    limit: int | None = None,
    results_dir: Path = RESULTS,
    progress: Callable[[str], None] = lambda _m: None,
    explain: bool = True,
) -> dict[str, Any]:
    dataset = SUITE_DATASETS[suite]
    items = select(load(dataset), split)[:limit]
    started = datetime.now(UTC)
    if suite == "extraction":
        scores, per_item, versions = run_extraction(items, num_gpu, progress)
    elif suite == "retrieval":
        scores, per_item, versions = run_retrieval(engine, items, progress)
    elif suite == "verdict":
        scores, per_item, versions = run_verdict(engine, items, num_gpu, progress, explain)
    else:
        raise ValueError(f"unknown suite {suite!r}")
    provenance = Counter(
        i.get("verdict_provenance") or i.get("provenance") or "unknown" for i in items
    )
    record: dict[str, Any] = {
        "suite": suite,
        "suite_version": SUITE_VERSION,
        "dataset": dataset,
        "dataset_hash": file_hash(dataset),
        "split": split,
        "limit": limit,
        "code_commit": _commit(),
        "versions": versions,
        "label_provenance": dict(provenance),
        "provisional": "ai_drafted" in provenance,
        "started_at": started.isoformat(timespec="seconds"),
        "scores": scores,
    }
    _store(engine, record, per_item)
    out_dir = results_dir / suite
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = f"{started:%Y%m%d}-{record['code_commit'] or 'nocommit'}-{split}"
    body = json.dumps(record, indent=2, sort_keys=True) + "\n"
    (out_dir / f"{stamp}.json").write_text(body, encoding="utf-8", newline="\n")
    if limit is None:
        (out_dir / f"latest-{split}.json").write_text(body, encoding="utf-8", newline="\n")
    return record


def _store(engine: Engine, record: dict[str, Any], per_item: dict[str, Any]) -> None:
    with engine.begin() as conn:
        run_id = conn.execute(
            text(
                """
                INSERT INTO eval.run (suite, dataset, dataset_hash, split, code_commit,
                                      versions, scores, started_at)
                VALUES (:suite, :dataset, :hash, :split, :commit,
                        CAST(:versions AS jsonb), CAST(:scores AS jsonb), :started)
                RETURNING run_id
                """
            ),
            {
                "suite": record["suite"],
                "dataset": record["dataset"],
                "hash": record["dataset_hash"],
                "split": record["split"],
                "commit": record["code_commit"],
                "versions": json.dumps(record["versions"]),
                "scores": json.dumps(record["scores"]),
                "started": record["started_at"],
            },
        ).scalar_one()
        for item_id, result in per_item.items():
            conn.execute(
                text(
                    "INSERT INTO eval.item_result (run_id, item_id, result) "
                    "VALUES (:run, :item, CAST(:result AS jsonb))"
                ),
                {"run": run_id, "item": item_id, "result": json.dumps(result, default=str)},
            )
    record["run_id"] = run_id
