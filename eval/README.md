# Evaluation data

Datasets, metrics and results: `docs/evaluation.md`.

| Path | What |
| --- | --- |
| `datasets/rag_factual_v1.jsonl` | 39 factual questions about 11 papers (dev and held-out) |
| `datasets/build_rag_factual_v1.py` | Builds it and checks every supporting passage against the stored text |
| `datasets/retrieval_creatine_v0.jsonl` | 12 creatine questions with judged articles |
| `datasets/frozen_hashes.json` | Hash of each dataset's held-out items; a unit test fails if they change |
| `results/<suite>/latest-<split>.json` | Latest scores per suite |
| `archive/verdict-engine/` | The removed verdict engine's datasets, benchmarks and results (superseded) |

```powershell
uv run supsci evaluate --suite rag --split dev
uv run supsci evaluate --suite rag --split heldout
uv run supsci evaluate --suite retrieval
```
