"""BGE-M3 check (ADR-017): are Ollama's vectors the same as the original model's?

Embeds the same texts with Ollama's `bge-m3` and with the reference BAAI/bge-m3 through
sentence-transformers (CPU), then reports cosine similarity per text and whether the two models
rank neighbours the same way.

Run:  uv run --group embedcheck python eval/bench/embed_check.py
"""

import json
import random
import statistics
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

from supsci.llm.ollama import embed

HERE = Path(__file__).parent
OUT = HERE.parent / "results" / "m1" / "embed_check.json"


def load_texts() -> list[dict[str, str]]:
    rows = []
    for line in (HERE / "embed" / "dsld_statements.tsv").read_text(encoding="utf-8").splitlines():
        _, _, text = line.partition("\t")
        if text.strip():
            rows.append({"lang": "en", "source": "dsld", "text": text.strip()})
    random.Random(42).shuffle(rows)
    rows = rows[:200]
    # Multilingual texts: the model-written explanations from the M1 run (ar, fr, ja, en).
    for f in sorted((HERE.parent / "results" / "m1" / "prompt-v1").glob("*.json")):
        for ex in json.loads(f.read_text(encoding="utf-8")).get("explanations", []):
            rows.append({"lang": ex["lang"], "source": f.stem, "text": ex["text"]})
    return rows


def normalise(m: np.ndarray) -> np.ndarray:
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def main() -> None:
    rows = load_texts()
    texts = [r["text"] for r in rows]
    ollama = normalise(np.array(embed("bge-m3", texts), dtype=np.float64))
    ref_model = SentenceTransformer("BAAI/bge-m3", device="cpu")
    ref = normalise(np.asarray(ref_model.encode(texts, batch_size=8), dtype=np.float64))

    cos = (ollama * ref).sum(axis=1)
    by_lang: dict[str, list[float]] = {}
    for r, c in zip(rows, cos, strict=True):
        by_lang.setdefault(r["lang"], []).append(float(c))

    # Neighbour agreement: for each text, do both models pick the same 10 nearest texts?
    k = 10
    sim_o, sim_r = ollama @ ollama.T, ref @ ref.T
    np.fill_diagonal(sim_o, -1)
    np.fill_diagonal(sim_r, -1)
    overlap = [
        len(set(np.argsort(-sim_o[i])[:k]) & set(np.argsort(-sim_r[i])[:k])) / k
        for i in range(len(texts))
    ]

    summary = {
        "texts": len(texts),
        "dimensions": {"ollama": int(ollama.shape[1]), "reference": int(ref.shape[1])},
        "cosine_min": round(float(cos.min()), 4),
        "cosine_median": round(float(np.median(cos)), 4),
        "cosine_mean": round(float(cos.mean()), 4),
        "share_above_0_99": round(float((cos > 0.99).mean()), 3),
        "cosine_by_language": {
            lang: {"n": len(v), "median": round(statistics.median(v), 4), "min": round(min(v), 4)}
            for lang, v in by_lang.items()
        },
        "top10_neighbour_overlap_mean": round(statistics.mean(overlap), 3),
    }
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
