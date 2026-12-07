# Supplement Science

*What supplements promise, what science supports.* A multilingual sports nutrition evidence platform: it compares supplement marketing claims and label formulations with open-access research and explains traceable verdicts. It summarises evidence; it is not medical advice.

Status: Phase 6, milestone M0 (skeleton). See [docs/status.md](docs/status.md) and [docs/plan.md](docs/plan.md). New to the project? Start with [docs/learning/00-where-we-are.md](docs/learning/00-where-we-are.md).

## Quick start (Windows PowerShell)

Needs Docker Desktop running and [uv](https://docs.astral.sh/uv/).

```powershell
Copy-Item .env.example .env        # then set your own POSTGRES_PASSWORD in .env
uv sync --group dbt                # install Python 3.13 libraries into .venv
docker compose up -d               # start the supsci-postgres container (port 55432)
uv run alembic upgrade head        # enable pgvector, create schemas
uv run supsci doctor               # check the database and pgvector
uv run pytest                      # all tests (unit + integration)
uv run supsci dbt debug          # dbt connection check (reads .env)
```

Stop the database with `docker compose down` (data is kept in the `supsci-pgdata` volume); `docker compose down -v` also deletes the data.

## Checks

```powershell
uv run ruff check .; uv run ruff format --check .; uv run pyright; uv run pytest
```
