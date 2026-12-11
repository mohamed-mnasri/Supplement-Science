# Setup and demo

Tested on Windows 11 with PowerShell, Docker Desktop, uv and Ollama (NVIDIA GPU). Everything is
free and local; no API keys are needed.

## 1. Install

```powershell
Copy-Item .env.example .env        # set POSTGRES_PASSWORD
uv sync --group dbt
docker compose up -d               # container supsci-postgres, volume supsci-pgdata, port 55432
uv run alembic upgrade head        # raw, app and eval tables
uv run supsci doctor               # PostgreSQL and pgvector versions
uv run supsci dbt build            # core tables (empty until data is loaded)
ollama pull qwen3.5:4b
ollama pull bge-m3
```

Checked on 2026-12-11 against a new, empty database: migrations, `dbt build` (60 models and
tests pass) and every page load, showing empty lists. The app needs `dbt build` to have run
once, because its queries read the `core` tables.

Undo: `docker compose down` stops the database and keeps the data; `docker compose down -v` also
deletes the data volume.

## 2. Load data (about two hours, mostly model time)

```powershell
uv run supsci ingest-labels --query creatine      # repeat per supplement search term
uv run supsci ingest-articles --ingredient creatine
uv run supsci dbt build                             # core.* tables and tests
uv run supsci screen-articles --ingredient creatine
uv run supsci enrich                                # chunks + BGE-M3 embeddings
```

Ingredient keys: creatine, caffeine, beta-alanine, citrulline, bcaa, eaa, protein, pre-workout.
Every job is resumable (`--resume`) and idempotent.

## 3. Run

```powershell
$env:SUPSCI_LLM_CACHE = ".cache/llm.sqlite"   # optional: cache model answers
uv run supsci serve                            # http://127.0.0.1:8000
```

`SUPSCI_RAG_MODEL` changes the answer model (default `qwen3.5:4b`).

## 4. Two-minute demo

1. **Research**: search "creatine sleep deprivation". Hybrid search returns trials with the
   matching passages.
2. Tick two papers, **Compare selected**: metadata and abstracts side by side.
3. **Ask about selected**: "What doses were used?" The answer arrives with quotes, each tagged
   with its paper and section.
4. Ask "Does creatine improve strength?": the assistant explains that it reports what papers
   say and doesn't make efficacy judgements; "What did the authors report about strength?"
   is answered.
5. Ask "Who funded the study?": "This could not be established from the selected papers."
6. **Products**: search "pre-workout", tick two labels, **Compare selected**: per-serving
   amounts, "not stated" where a label is silent.
7. Open "Hooligan Extreme Pre-Workout" (DSLD 273133): label history shows beta-alanine going
   from 3200 mg to 1600 mg between two NIH captures.

## 5. Kubernetes (optional)

See [deployment.md](deployment.md).

## 6. Evaluate

```powershell
uv run supsci evaluate --suite rag --split all     # or dev, heldout, fresh
uv run supsci evaluate --suite retrieval
```
