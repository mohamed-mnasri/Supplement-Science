"""M3 retrieval baseline: full-text only vs dense only vs hybrid, on 12 creatine questions.

Step 1 `pool`: run every query in the three modes (top 10 passages each) and write the pooled
articles to eval/retrieval/pool_m3.csv with an empty `relevant` column (1 = the article studies
this question with creatine, 0 = not).
Step 2 `score`: read the judged pool and report, per mode, precision@10 (share of the 10
passages that come from a relevant article), nDCG@10 and recall of the relevant articles found
by any mode (pooled recall). Writes eval/retrieval/baseline_m3.json.

Run: uv run python eval/retrieval/baseline_m3.py pool | score
Judging is at article level (title), a cheaper proxy than passage labels; M4 adds passage-level
labels on the dev and frozen sets.
"""

import csv
import json
import math
import sys
from pathlib import Path

from sqlalchemy import create_engine

from supsci.config import get_settings
from supsci.llm.ollama import embed
from supsci.retrieval.search import EMBED_MODEL, search

QUERIES = {
    "q01": "Creatine supplementation increases muscle strength",
    "q02": "Creatine improves sprint and power output",
    "q03": "Creatine increases lean body mass",
    "q04": "Creatine improves endurance performance",
    "q05": "Creatine improves memory and cognitive function",
    "q06": "Creatine speeds recovery and reduces muscle damage after exercise",
    "q07": "Creatine causes cramping and dehydration",
    "q08": "Creatine HCl is absorbed better than creatine monohydrate",
    "q09": "A creatine loading phase of 20 g per day",
    "q10": "Creatine supplementation and kidney function safety",
    "q11": "Creatine with resistance training in older adults",
    "q12": "Creatine supplementation in women",
}
MODES = ["fulltext", "dense", "hybrid"]
K = 10
POOL = Path("eval/retrieval/pool_m3.csv")
OUT = Path("eval/retrieval/baseline_m3.json")


def run_all() -> dict[str, dict[str, list[tuple[str, str]]]]:
    engine = create_engine(get_settings().database_url)
    results: dict[str, dict[str, list[tuple[str, str]]]] = {}
    with engine.connect() as conn:
        for qid, q in QUERIES.items():
            vector = embed(EMBED_MODEL, [q])[0]
            results[qid] = {
                mode: [(h.pmcid, h.title) for h in search(conn, q, k=K, mode=mode, vector=vector)]
                for mode in MODES
            }
    return results


def pool() -> None:
    rows: dict[tuple[str, str], dict[str, str]] = {}
    for qid, by_mode in run_all().items():
        for mode, hits in by_mode.items():
            for pmcid, title in hits:
                row = rows.setdefault(
                    (qid, pmcid),
                    {
                        "query_id": qid,
                        "query": QUERIES[qid],
                        "pmcid": pmcid,
                        "title": title,
                        "modes": "",
                        "relevant": "",
                    },
                )
                if mode not in row["modes"]:
                    row["modes"] = (row["modes"] + " " + mode).strip()
    with POOL.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f, fieldnames=["query_id", "query", "pmcid", "title", "modes", "relevant"]
        )
        w.writeheader()
        w.writerows(rows.values())
    print(f"{len(rows)} query-article pairs -> {POOL}")


def score() -> None:
    labels = {
        (r["query_id"], r["pmcid"]): r["relevant"] == "1"
        for r in csv.DictReader(POOL.open(encoding="utf-8"))
    }
    relevant_per_query = {
        qid: {p for (q, p), rel in labels.items() if q == qid and rel} for qid in QUERIES
    }
    summary: dict[str, dict[str, float]] = {}
    for mode, by_query in _by_mode(run_all()).items():
        p_at_k, ndcg, recall = [], [], []
        for qid, hits in by_query.items():
            rel = [labels.get((qid, pmcid), False) for pmcid, _ in hits]
            p_at_k.append(sum(rel) / K)
            dcg = sum(1 / math.log2(i + 2) for i, r in enumerate(rel) if r)
            ideal = sum(1 / math.log2(i + 2) for i in range(min(K, sum(rel) or 1)))
            ndcg.append(dcg / ideal if sum(rel) else 0.0)
            found = {pmcid for pmcid, _ in hits} & relevant_per_query[qid]
            if relevant_per_query[qid]:
                recall.append(len(found) / len(relevant_per_query[qid]))
        summary[mode] = {
            "precision_at_10": round(sum(p_at_k) / len(p_at_k), 3),
            "ndcg_at_10": round(sum(ndcg) / len(ndcg), 3),
            "pooled_recall": round(sum(recall) / len(recall), 3),
        }
    OUT.write_text(json.dumps({"queries": len(QUERIES), "k": K, "modes": summary}, indent=2))
    print(json.dumps(summary, indent=2))


def _by_mode(results):  # type: ignore[no-untyped-def]
    return {mode: {qid: by_mode[mode] for qid, by_mode in results.items()} for mode in MODES}


if __name__ == "__main__":
    {"pool": pool, "score": score}[sys.argv[1]]()
