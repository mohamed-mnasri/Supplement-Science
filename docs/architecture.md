# Architecture

Supplement Science is a modular monolith (ADR-011): one Python package, `supsci`, with data
jobs, a retrieval layer, a small RAG module and a FastAPI web app, over one PostgreSQL database.

```
 NIH DSLD API ──► ingest-labels ──► raw.dsld_label (JSONB) ──► dbt ──► core.label_version
                                                                     core.label_ingredient
                                                                     core.label_statement
                                                                     core.product
                                                                     core.formulation_change
 PubMed Central ─► ingest-articles ► raw.pmc_article (JATS) ──► dbt ──► core.article
   (CC BY / CC0)                                                        │
                                   screen-articles (rules + Qwen) ◄─────┘
                                     app.article_screening
                                   enrich (chunk + BGE-M3 embed)
                                     app.chunk (text, tsvector, vector(1024))

 Browser ──► FastAPI + Jinja2 + HTMX ──► supsci.explore  (SQL over core.* and app.*)
                                    └──► supsci.rag      (hybrid search ─► Qwen 3.5 4B ─► checks)
```

## Components

| Component | Where | Notes |
| --- | --- | --- |
| PostgreSQL 17 + pgvector | Docker container `supsci-postgres` (compose.yaml) | Schemas `raw`, `core` (dbt), `app`, `eval`. Alembic migrations create `raw`, `app` and `eval` tables. |
| dbt | `dbt/` | Staging, intermediate and core models for labels and articles; tests in `schema.yml`; seeds for units and ingredient synonyms. |
| Ollama (host) | Windows host, port 11434 (ADR-022) | `qwen3.5:4b` for screening and answers, `bge-m3` for embeddings. A GPU temperature guard pauses model calls at 78 °C and resumes at 68 °C. |
| Data jobs | `supsci.jobs`, CLI `supsci ...` | Idempotent and resumable through a Postgres work queue (`app.job_run`/items). |
| Retrieval | `supsci.retrieval` | Section-aware JATS chunking (≤300 words, overlap); hybrid search. |
| Explore | `supsci.explore` | Deterministic SQL for products, comparison, history, paper lists and paper detail. |
| RAG | `supsci.rag` | Selected-paper question answering with quote and number checks. |
| Web app / API | `supsci.api` | Server-rendered pages, HTMX for the answer panel, JSON endpoints ([api.md](api.md)). |
| Evaluation | `supsci.jobs.evaluate`, `eval/` | Retrieval and RAG suites; results in `eval/results/` and `eval.run`. |
| CI | `.github/workflows/ci.yml` | Ruff, Pyright (strict), unit tests; migrations up/down/up, integration tests and `dbt build` against a pgvector service container; app image build and `terraform validate`. |
| Local Kubernetes | `Dockerfile`, `infra/` | App image on a single-node kind cluster, resources created by Terraform's Kubernetes provider ([deployment.md](deployment.md)). |

## Data flow

1. **Labels.** `supsci ingest-labels` searches the DSLD API and stores each label version as a
   raw JSONB snapshot with a content hash, including the other versions NIH links as the same
   product. dbt normalises it: ingredient rows with amounts converted to mg where the unit is a
   mass, serving sizes, statements, product groups and an inferred version order.
2. **Formulation history.** `core.formulation_change` compares consecutive label versions of the
   same product that share a normalised brand and name. It records ingredients added or removed,
   amount changes of 2% or more (same unit) and serving changes. Every row has status
   `detected`: the comparison is automatic, and dates are NIH capture dates, not the date a
   manufacturer changed a formula.
3. **Research.** `supsci ingest-articles` searches PubMed Central per supplement and stores CC BY
   / CC0 full text (JATS). `supsci screen-articles` keeps an article for a supplement when rules
   (the supplement named in title/abstract, exclusion patterns) and a short Qwen relevance check
   agree; it also records a study type and evidence tags (trial, review, animal, in vitro).
   `supsci enrich` chunks screened articles by section and embeds each chunk with BGE-M3.
4. **Search.** Hybrid search runs PostgreSQL full-text search (`to_tsvector`/`to_tsquery`,
   ranked with `ts_rank_cd` and length normalisation; this is not BM25) and exact cosine search
   over pgvector, 50 candidates each, with the same filters (screened
   relevant, not retracted, optional supplement, optional list of papers), and fuses the two
   rankings with reciprocal rank fusion (k = 60).
5. **Ask the papers.** See below.

## Source-grounded answers and citation verification

`supsci.rag.ask(question, pmcids)`:

1. **Scope check (code).** General efficacy or safety questions ("Does creatine improve
   strength?", "Is caffeine safe?"), personal advice, "the best …" and "which study is right"
   are declined before any model call. Questions about what a paper or its authors reported
   ("What dose did the authors recommend?", "Did creatine improve strength in this study?")
   stay in scope. It is a regular expression, so it is a guard, not a classifier.
2. **Sources.** A bibliographic record per selected paper plus hybrid-search passages from each
   selected paper: one question embedding, searched per paper, at most 4 passages per paper and
   8 in all (2 each for 3–4 papers). The question and the passages are wrapped in tags and the
   prompt tells the model to treat them as data, not instructions.
3. **One model call.** Qwen 3.5 4B, JSON schema: first the exact sentences that contain the
   answer with their source ids, then a one-to-two sentence restatement, then a status.
4. **Checks (code).**
   - Each quote must appear word for word in the source it names (case, whitespace, quote-mark
     and dash styles normalised; at least three words, two in a bibliographic record). Failed
     quotes are dropped; with none left the answer is "This could not be established from the
     selected papers."
   - The paraphrase is shown only if every quantity in it (number and unit; number words are
     converted, so "thirty" must match "30") occurs with the same unit in the verified quotes,
     and every content word occurs in them (by 5-letter stem; attribution words such as
     "authors reported" are allowed; a negation needs a negation in the quotes).
   - Otherwise the answer is **extractive**: the verified quotes themselves, each with its paper
     and section. This rejects some good paraphrases but never shows an added number, unit,
     negation or statement.
5. **Display.** The answer, then each verified quote with paper and section.

What this does not guarantee: a verified quote can be real but beside the point, and a
paraphrase made only of words from the quotes can still recombine them wrongly (for example
attach a value to the wrong group). Quotes are always shown so the reader can check.

## Design choices kept from the earlier phases

ADR-012 (raw snapshots + dbt core), ADR-016 (FastAPI + Jinja2 + HTMX), ADR-017 (Postgres full
text + pgvector + RRF), ADR-020/022 (Windows host, Ollama on the host), ADR-024 (uv, Ruff,
Pyright, pytest), ADR-025 (qwen3.5:4b).

## Not implemented

A local Kubernetes deployment managed by Terraform exists for the web app only (ADR-027);
the CronJob-based job orchestration of ADR-013, Prometheus/Grafana (ADR-018) and
row-level-security workspaces (ADR-015) were not built. The verdict engine of ADR-014 and the multilingual features of
ADR-009 were removed (ADR-026).
