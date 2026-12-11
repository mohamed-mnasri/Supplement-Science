# Deployment

## What exists

- **Local**: Docker Compose runs PostgreSQL 17 + pgvector (`supsci-postgres`); the app, jobs and
  dbt run from the uv virtual environment on the host; Ollama runs on the host.
- **CI** (GitHub Actions): lint, strict type check and unit tests on every push and pull request;
  a second job starts a pgvector service container, runs migrations up, down and up again, the
  integration tests and `dbt build`.

## What does not exist

There is no application container image, no Kubernetes manifests and no Terraform in this
repository. Those were planned (ADR-013, ADR-019, ADR-021) and not built; nothing in the docs or
the demo should claim them. There is no hosted deployment; the app is meant to run locally.

## Running it elsewhere

The app needs Python 3.13, a PostgreSQL 17 database with pgvector and the loaded data, and an
Ollama server with `qwen3.5:4b` and `bge-m3` (`OLLAMA_URL`). Settings come from `.env`
(`POSTGRES_*`, `OLLAMA_URL`). For a demo on another machine, restore a `pg_dump` of the database
rather than re-running the ingest.
