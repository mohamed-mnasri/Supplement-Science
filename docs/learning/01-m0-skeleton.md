# Lesson M0: the project skeleton

Read this before looking at the M0 code. About 15 minutes. New words are in **bold** and also listed in the glossary of [00-where-we-are.md](00-where-we-are.md).

## What M0 builds, in one sentence

An empty but working project: our Python code can be installed and tested, a database runs in a container, the database tables can be created by code, and GitHub checks every change automatically.

Nothing about supplements yet. This is the foundation, like pouring a slab before building walls.

## 1. A Python project and its dependencies

Our code uses libraries written by others (for example FastAPI for the web API, SQLAlchemy to talk to the database). These are **dependencies**.

Two problems appear quickly:

- Two projects on the same laptop may need different versions of the same library.
- Your laptop and GitHub's test machine must install *exactly* the same versions, or a test can pass on one and fail on the other.

The fixes:

| Piece | What it is | File |
| --- | --- | --- |
| **Virtual environment** | A private folder of libraries just for this project (`.venv`), so nothing clashes with other projects | `.venv/` (not committed) |
| **pyproject.toml** | The project's ID card: its name, Python version, and the libraries it needs, with loose version ranges ("FastAPI 0.115 or newer") | `pyproject.toml` |
| **Lock file** | The exact version of every library and sub-library that was installed, so every machine gets the same set | `uv.lock` |
| **uv** | The tool that reads `pyproject.toml`, creates `.venv`, writes `uv.lock` and installs everything | — |

Everyday picture: `pyproject.toml` is a shopping list ("milk, any brand"); `uv.lock` is the receipt ("Brand X milk, 1 L, batch 42"). Anyone with the receipt buys exactly the same things.

Commands you will use:

```powershell
uv sync              # install exactly what uv.lock says
uv run pytest        # run the tests inside the project's environment
uv run supsci --help # run our own command-line tool
```

## 2. Our package: `supsci`

All our code lives in `src/supsci/`. The folders match the architecture:

| Folder | Will hold |
| --- | --- |
| `sources/` | Code that downloads from DSLD, PubMed, PMC, Crossref |
| `domain/` | Pure logic: unit conversion, dose comparison, verdict rules. No internet, no database. Easiest to test |
| `llm/` | Talking to Ollama |
| `retrieval/` | Search: keyword, vector, hybrid |
| `jobs/` | Batch jobs (ingest, embed, evaluate) |
| `api/` | The web API and pages |

In M0 most folders are empty placeholders. `supsci` also becomes a command you can type, thanks to one line in `pyproject.toml`.

## 3. Containers, images and volumes

You met containers in the main guide. Three more words:

| Word | Meaning | Everyday picture |
| --- | --- | --- |
| **Image** | A frozen, downloadable template of a container (for us `pgvector/pgvector:pg17`) | A recipe |
| **Container** | A running copy of an image | A dish cooked from the recipe |
| **Volume** | Storage that lives outside the container, so data survives if the container is deleted | A fridge: throw the dish away, the leftovers stay |

Without a volume, deleting the database container deletes all its data. With the named volume `supsci-pgdata`, you can delete and recreate the container and the data is still there.

### Ports

A program inside a container listens on a **port** (a numbered door). PostgreSQL uses door 5432 inside its container. To reach it from Windows we connect a Windows door to the container door. Your laptop already has another project's PostgreSQL on Windows door 5432, so ours uses **55432 → 5432**: Windows door 55432 leads to the container's door 5432.

### Docker Compose

Starting a container by hand needs a long command. **Compose** writes all of it in one file, `compose.yaml`, and starts everything with `docker compose up -d` (`-d` = run in the background). Ours has one service now (the database); the API joins later.

Every name starts with `supsci-` (container, volume, network) so nothing touches your other project.

## 4. Secrets stay out of git

The database password must not be in the code on GitHub. Pattern:

- `.env.example` (committed): lists the settings with harmless example values.
- `.env` (never committed; `.gitignore` blocks it): your real values. You create it by copying the example.

Compose and our Python code both read `.env`.

## 5. Who creates the tables: Alembic and dbt

A database starts empty. Tables must be created by code, so that anyone can rebuild the same database from scratch. Two tools share this job (decided in Phase 2):

| Tool | Owns | How it works |
| --- | --- | --- |
| **Alembic** | The `app` and `eval` schemas: tables our application writes to (chunks, embeddings, claims, verdicts) | **Migrations**: numbered Python files, each one a step ("create table X", "add column Y"). `alembic upgrade head` applies all steps not yet applied. Like save points in a game you can move forward and back between |
| **dbt** | The `staging`, `intermediate`, `core` schemas: cleaned, modelled data built from raw downloads | **Models**: SQL `SELECT` files; dbt turns each into a table or view, in the right order, and runs data tests on them |

A **schema** is a folder inside the database that groups tables.

In M0, the first Alembic migration only switches on pgvector (`CREATE EXTENSION vector`) and creates the empty schemas. dbt gets its project files and a connection check (`dbt debug`).

## 6. Code quality tools and tests

| Tool | Job | Command |
| --- | --- | --- |
| **Ruff** | Checks style and common mistakes, and formats the code consistently | `uv run ruff check .` / `uv run ruff format .` |
| **Pyright** | Reads the code and catches **type** mistakes before running it (for example passing text where a number is expected) | `uv run pyright` |
| **pytest** | Runs the tests: small functions that call our code and check the answer | `uv run pytest` |

## 7. CI: GitHub checks every change

**CI** (continuous integration) means a fresh machine at GitHub runs Ruff, Pyright and pytest on every pull request. If any fails, the PR shows a red cross. It catches "works on my laptop" problems. Ours lives in `.github/workflows/ci.yml`.

## Warm-up questions (answer before or after reading the code)

1. What is the difference between `pyproject.toml` and `uv.lock`?
2. If you run `docker compose down` and then `docker compose up -d`, is the data still there? What if you add `-v` to `down`?
3. Why does our database listen on Windows port 55432 instead of 5432?
4. Alembic and dbt both create tables. Which one creates the table that stores embeddings, and why that one?

## Your part in M0 (queued for when you are back)

**Explain it:** open `compose.yaml` and explain each line of the `supsci-postgres` service in your own words: image, ports, volume, environment, healthcheck. Then answer warm-up question 2 by actually trying it on your laptop.
