# Evaluation data

How the datasets are built and labelled, and how each metric is computed: `docs/evaluation.md`.

| Path | What |
| --- | --- |
| `datasets/claims_creatine_v1.jsonl` | 78 creatine claims with expected verdicts (dev and frozen splits); 30 also have reviewed structured fields |
| `datasets/build_claims_creatine_v1.py` | Builds the claims file and its seeded frozen split |
| `datasets/retrieval_creatine_v0.jsonl` | 12 creatine questions with judged articles |
| `datasets/frozen_hashes.json` | Hash of each dataset's frozen items; a unit test fails if they change |
| `results/<suite>/latest-<split>.json` | Latest scores per suite, with dataset hash, commit and model versions |

Run a suite:

```powershell
uv run supsci evaluate --suite retrieval
uv run supsci evaluate --suite extraction
uv run supsci evaluate --suite verdict --split frozen
```

Every run is also stored in the database (`eval.run`, `eval.item_result`).
