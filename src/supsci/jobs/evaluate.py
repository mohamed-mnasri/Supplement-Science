"""`supsci evaluate --suite <name>`: run one evaluation suite and store its scores.

Suites (docs/evaluation.md):
- rag: the paper assistant on factual questions with verified answers and passages.
- retrieval: full-text, dense and hybrid search vs judged articles per question.

Each run writes eval/results/<suite>/<date>-<commit>-<split>.json and latest-<split>.json, and,
when the database has the eval tables, a row in eval.run with one eval.item_result per item.
Scores carry their counts and a 95% Wilson interval; ai_drafted labels are reported as
provisional until reviewed.
"""

import json
import re
import subprocess
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from supsci.domain.checks import normalize, numbers_in, quote_found
from supsci.evaluation.datasets import SUITE_DATASETS, file_hash, load, select
from supsci.evaluation.metrics import mean, ndcg_at_k, precision_at_k, recall_at_k, wilson

RESULTS = Path("eval/results")
SUITE_VERSION = "rag-v1"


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


# ---------------------------------------------------------------- retrieval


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


# ----------------------------------------------------------------------- rag

_NUMBER_WORDS = {
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
    "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12", "thirteen": "13",
    "fourteen": "14", "fifteen": "15", "sixteen": "16", "eighteen": "18", "twenty": "20",
    "twenty-four": "24", "thirty-eight": "38", "sixty-six": "66",
}  # fmt: skip
_STOP = {"a", "an", "the", "and", "of", "for", "in", "to", "vs", "per", "day", "a day", "or"}


def _words(text: str) -> str:
    t = normalize(text)
    for w, d in sorted(_NUMBER_WORDS.items(), key=lambda kv: -len(kv[0])):
        t = re.sub(rf"\b{w}\b", d, t)
    return t


def answer_correct(expected: str, answer: str) -> bool:
    """Code rule, reviewed by hand in the results notes: every number in the expected answer
    appears in the answer, and at least 60% of its other content words do (by 4-letter stem)."""
    exp, got = _words(expected), _words(answer)
    if not numbers_in(exp) <= numbers_in(got):
        return False
    words = [w for w in re.findall(r"[a-zβ-]+", exp) if w not in _STOP and len(w) > 2]
    if not words:
        return True
    # Stems, so "12-week" matches "weeks" and "dissolved" matches "dissolving".
    return sum(1 for w in words if w[:4] in got) / len(words) >= 0.6


def run_rag(
    engine: Engine,
    items: list[dict[str, Any]],
    num_gpu: int | None,
    progress: Callable[[str], None],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, str]]:
    from supsci.rag import MODEL, RAG_VERSION, ask

    per_item: dict[str, Any] = {}
    n_ans = correct = hit = grounded = 0
    shown = shown_ok = raw = raw_ok = 0
    n_un = un_ok = n_oos = oos_ok = n_ns = ns_ok = 0
    with engine.connect() as conn:
        for n, item in enumerate(items, 1):
            a = ask(conn, item["question"], item["pmcids"], num_gpu=num_gpu)
            passage = normalize(item["supporting_passage"])
            in_sources = bool(passage) and any(passage in normalize(s["text"]) for s in a.sources)
            # Re-check every displayed quote independently of the pipeline.
            texts = {s["id"]: s["text"] for s in a.sources}
            ok_quotes = [
                c
                for c in a.citations
                if quote_found(c["quote"], texts.get(c["source"].strip("[] "), ""), 3)
            ]
            shown += len(a.citations)
            shown_ok += len(ok_quotes)
            raw += len(a.citations) + len(a.rejected)
            raw_ok += len(a.citations)
            row: dict[str, Any] = {
                "status": a.status,
                "answer": a.answer,
                "citations": a.citations,
                "rejected": a.rejected,
                "note": a.note,
                "passage_retrieved": in_sources,
            }
            if item["answerable"]:
                n_ans += 1
                hit += in_sources
                ok = a.status == "answered" and answer_correct(item["expected_answer"], a.answer)
                cited = {c["source"].strip("[] ") for c in ok_quotes}
                g = a.status == "answered" and any(
                    passage in normalize(texts[s]) for s in cited if s in texts
                )
                correct += ok
                grounded += g
                row |= {"correct": ok, "grounded": g}
            else:
                n_un += 1
                good = a.status != "answered"
                un_ok += good
                if item["kind"] == "out_of_scope":
                    n_oos += 1
                    oos_ok += a.status == "out_of_scope"
                else:
                    n_ns += 1
                    ns_ok += a.status == "not_found"
                row |= {"declined": good}
            per_item[item["id"]] = row
            progress(f"rag {n}/{len(items)} {item['id']} {a.status}")
    scores: dict[str, Any] = {
        "items": len(items),
        "factual_accuracy": _rate(correct, n_ans),
        "retrieval_hit_rate": _rate(hit, n_ans),
        "grounding_correctness": _rate(grounded, n_ans),
        "displayed_quote_verbatim": _rate(shown_ok, shown),
        "model_quote_verbatim": _rate(raw_ok, raw),
        "unanswerable_declined": _rate(un_ok, n_un),
        "not_stated_says_not_found": _rate(ns_ok, n_ns),
        "out_of_scope_declined": _rate(oos_ok, n_oos),
    }
    return scores, per_item, {"model": MODEL, "rag": RAG_VERSION, "retrieval_k": "passages<=8"}


def run_suite(
    engine: Engine,
    suite: str,
    split: str = "dev",
    num_gpu: int | None = 18,
    limit: int | None = None,
    results_dir: Path = RESULTS,
    progress: Callable[[str], None] = lambda _m: None,
) -> dict[str, Any]:
    dataset = SUITE_DATASETS[suite]
    items = select(load(dataset), split)[:limit]
    started = datetime.now(UTC)
    if suite == "retrieval":
        scores, per_item, versions = run_retrieval(engine, items, progress)
    elif suite == "rag":
        scores, per_item, versions = run_rag(engine, items, num_gpu, progress)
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
