# Supplement Science

An end-to-end Retrieval-Augmented Generation (RAG) and data engineering platform for supplement research and product intelligence. It combines structured supplement label data with unstructured scientific literature through hybrid keyword and vector retrieval, enabling source-grounded research Q&A, verified citations, ingredient comparison and historical formulation tracking.

Built with Python, PostgreSQL, pgvector, dbt, BGE-M3, Ollama and FastAPI, the platform runs entirely locally using a 4B language model. Application deployment is supported through Docker, Kubernetes and Terraform, with automated testing and GitHub Actions CI.

## What it does

| Feature | What you get |
| --- | --- |
| **Product explorer** | 2,534 label versions of 1,434 sports-supplement products from the NIH Dietary Supplement Label Database: ingredients, amounts and forms, serving size, servings per container, maximum daily servings, physical form, the manufacturer's own statements (shown as printed) and a link to the original label. Missing values are shown as "not stated". |
| **Product comparison** | Two to four products side by side, one row per ingredient. Amounts are per serving as declared; per-day amounts appear only when the label states the maximum servings a day. Nothing is scored or recommended. |
| **Label history** | For the 435 products that NIH links to more than one label version: the versions in order and the detected differences between consecutive versions (ingredients added or removed, amount and serving changes, 1,124 detected changes in all). |
| **Research explorer** | 1,031 open-access papers screened as relevant to eight supplements (creatine, protein, caffeine, BCAAs, beta-alanine, pre-workout blends, citrulline, EAAs). Browse by supplement, filter by study type and year, or search in natural language with hybrid search (Postgres full text + BGE-M3 vectors in pgvector, fused with reciprocal rank fusion). Each result shows the title, journal, year, study type, matching excerpts and a link to PubMed Central. |
| **Ask the papers** | Select up to four papers and ask a factual question (participants, doses, duration, methods, outcomes, the authors' conclusions). Retrieval is restricted to the selected papers; one model call writes a short answer with exact quotes; code checks every quote word for word against the paper and every number in the answer against the cited passages before anything is shown. If it can't be established from the papers, it says so. |
| **Research comparison** | Two to four papers side by side: year, journal, study type, supplements, abstract and source links, with "unavailable" where a value isn't recorded. |

## What it deliberately does not do

It does not judge whether a supplement works, rate the quality of studies or products, rank
products, resolve disagreements between studies, check manufacturer claims, give medical or
dosing advice, or infer a daily dose the label does not state. An earlier version tried to
produce verdicts on marketing claims; it was removed because a small local model could not make
those judgements reliably enough to show to people (see
[ADR-026](docs/decisions/ADR-026-research-platform.md)).

## Measured results

Paper assistant, 51 AI-drafted, passage-verified factual questions over 17 papers and eight
supplements, one consolidated run after the final fixes ([docs/evaluation.md](docs/evaluation.md)):

Questions not used during development (held-out + fresh, 26 answerable):

| Metric | Result |
| --- | --- |
| Retrieval hit rate (all supporting passages given to the model) | 22/26 |
| Answer cites the labelled passage | 20/26 |
| Factual accuracy, automatic scorer | 21/26 |
| Factual accuracy, manual review | 22/26 |
| Displayed quotes verbatim in the paper (all 51 questions) | 64/64 |
| Unanswerable or out-of-scope questions declined (all) | 10/10 |

Reference answers were drafted by an AI and checked against the papers automatically; the manual
review was not done by an independent person. The 15 dev questions (15/15) were used while
building the prompt and are not included above. 18 of 41 answers were shown as verified quotes
because a paraphrase added something the quotes did not support; both multi-paper questions
failed. The sets are small, so these are indications, not precise rates.

## Quick start (Windows PowerShell)

Needs Docker Desktop, [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com).
Full setup, including loading the data: [docs/setup.md](docs/setup.md).

```powershell
Copy-Item .env.example .env        # then set your own POSTGRES_PASSWORD in .env
uv sync --group dbt
docker compose up -d               # supsci-postgres on port 55432
uv run alembic upgrade head
uv run supsci dbt build
ollama pull qwen3.5:4b; ollama pull bge-m3
uv run supsci serve                # http://127.0.0.1:8000
```

## Documentation

- [docs/architecture.md](docs/architecture.md): components, data flow, citation verification
- [docs/setup.md](docs/setup.md): install, load data, run, demo script
- [docs/api.md](docs/api.md): web pages and JSON endpoints
- [docs/evaluation.md](docs/evaluation.md): datasets, metrics and results
- [docs/deployment.md](docs/deployment.md): development setup and the local Kubernetes deployment (Docker image, kind, Terraform)
- [docs/scope.md](docs/scope.md): scope and limitations
- [docs/decisions/](docs/decisions/index.md): architecture decision records

## Checks

```powershell
uv run ruff check .; uv run ruff format --check .; uv run pyright; uv run pytest
```

## Data and licences

Label data: NIH Office of Dietary Supplements, Dietary Supplement Label Database (public
domain). Research: PubMed Central open-access subset, CC BY and CC0 articles only for full text.
