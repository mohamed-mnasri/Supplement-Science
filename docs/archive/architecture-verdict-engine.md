> **Superseded (2026-12-11).** This document describes the earlier verdict engine, removed from the app in the simplification recorded in [ADR-026](../decisions/ADR-026-research-platform.md). It is kept for history; the code is in git history before that change.

# Architecture

Phase 2 proposal, 2026-12-07. Status: **accepted 2026-12-07**. Decisions are recorded as ADR-011 to ADR-019 (approved). Hardware-dependent choices were settled in Phase 3 (ADR-020 to ADR-022): Windows with Docker Desktop, kind created by Terraform, and Ollama on the Windows host.

**In one paragraph.** Supplement Science is a modular monolith: one Python codebase, built into one container image, run as an API service and a set of batch jobs. PostgreSQL with pgvector is the only datastore: raw source snapshots, dbt-modelled label and formulation tables, the evidence index (full-text and vector), claims, verdicts and evaluation results all live there. A local LLM (served by Ollama) does three narrow jobs: extract structured claims, extract study characteristics, and classify passage stance; it also writes explanations. It never computes numbers and never chooses a verdict: deterministic Python and SQL do both. Everything runs on a local Kubernetes cluster that Terraform provisions; Docker Compose is kept for the fast inner development loop.

## 1. Requirements recap

Functional scope is in [scope.md](scope.md) (Features 1-9, ADR-010 puts Feature 9 in core). The architecture must also show: Kubernetes, Terraform, PostgreSQL, pgvector, embeddings, vector search, advanced RAG, incremental ingestion, data modelling, data quality, automated evaluation, citations, access control, privacy, CI/CD, observability and failure recovery, all at zero cost on one Windows laptop with Docker Desktop (ADR-020).

Quality attributes, in priority order:

1. **Traceability and honesty**: every verdict links to claim, label version, formulation, sources and passages; unknowns stay unknown; abstention is a valid output.
2. **Reproducibility**: pinned data snapshots, model versions, prompt versions and infrastructure; the same inputs give the same verdict.
3. **Measurability**: every advanced technique is switched on only after it beats a baseline on the frozen evaluation set.
4. **Recoverability**: any job can crash and be re-run without duplicates or lost records.
5. **Fits one machine**: CPU/RAM/GPU budget set in Phase 3; no component that needs a cluster of machines.

## 2. Functional architecture

The nine features share four subsystems and one data model.

```mermaid
flowchart LR
  subgraph Sources
    DSLD[(DSLD API)]
    PMC[(PMC Cloud + E-utilities)]
    XREF[(Crossref retractions)]
    USER[User input: pasted claims, prices, private docs]
  end
  subgraph S1[Label and formulation pipeline]
    ING1[Label ingestion] --> NORM[Normalisation: ingredients, forms, units, servings]
    NORM --> HIST[Version and change detection]
  end
  subgraph S2[Claim Compiler]
    EXT[Structured claim extraction]
  end
  subgraph S3[Evidence retrieval and study profiling]
    ING2[Article ingestion + screening] --> CHUNK[Chunk + embed]
    CHUNK --> PROF[Study profile extraction]
    RET[Contradiction-aware hybrid retrieval]
  end
  subgraph S4[Verdict engine]
    GAP[Applicability + formulation gap]
    LVL[Evidence level]
    RULES[Verdict rules + abstention]
    EXPL[Grounded explanation, 4 languages]
  end
  DSLD --> ING1
  PMC --> ING2
  XREF --> ING2
  USER --> EXT
  ING1 -- label statements --> EXT
  EXT --> RET
  RET --> GAP
  NORM --> GAP
  PROF --> GAP
  GAP --> LVL --> RULES --> EXPL
```

| Feature | Delivered by |
| --- | --- |
| 1 Claim Compiler | S2 |
| 2 Ingredient vs Evidence Gap | S1 normalisation + S4 applicability |
| 3 Evidence Review | S3 retrieval + S4 stance aggregation |
| 4 Supplement Comparison | S1 + S4, plus user-entered prices |
| 5 Multilingual RAG | S3 (one shared index) + S4 explanation |
| 6 Research Quality Assessment | S3 study profiles |
| 7 Evidence levels | S4 |
| 8 Explainable verdicts | S4 |
| 9 Historical tracking | S1 version and change detection |

## 3. Application architecture (ADR-011, ADR-013)

One repository, one Python package (`supsci`), one container image, several entry points:

| Deployable | Entry point | Runs as | Scales by |
| --- | --- | --- | --- |
| `api` | FastAPI app (JSON API + server-rendered UI, ADR-016) | Kubernetes Deployment, 1-2 replicas | Replicas; CPU-bound, stateless |
| `ingest-labels` | `supsci jobs ingest-labels` | CronJob (daily) + manual Job | One run at a time (`concurrencyPolicy: Forbid`) |
| `ingest-articles` | `supsci jobs ingest-articles` | CronJob (weekly) + manual Job | One run at a time |
| `transform` | `dbt build` | Job triggered after ingestion | One run at a time |
| `enrich` | `supsci jobs enrich` (embed chunks, extract study profiles, extract claims) | Job with N parallel pods over a work queue table | Parallelism, bounded by GPU/CPU |
| `evaluate` | `supsci jobs evaluate --suite ...` | Manual Job | One run at a time |
| `postgres` | PostgreSQL 17 + pgvector | StatefulSet + PersistentVolume | Not scaled (single instance) |
| `ollama` | Ollama server | Deployment in cluster or host process (decided in Phase 3) | Not scaled |

Why not microservices: the subsystems share one data model and one release cadence, and one developer maintains them. Separate deployables from one image give workload isolation, independent scaling and failure isolation without network APIs between subsystems.

Internal layering inside `supsci`:

- `sources/`: thin clients for DSLD, E-utilities, PMC Cloud, Crossref (retry, throttling, raw snapshot writing).
- `domain/`: pure Python: unit conversion, dose comparison, applicability scoring, evidence levels, verdict rules. No I/O; most unit tests live here.
- `llm/`: one client for Ollama's OpenAI-compatible API, prompt templates (versioned files), JSON-schema-constrained calls, response validation.
- `retrieval/`: query building, hybrid search SQL, fusion, reranking.
- `jobs/`: idempotent batch jobs over a `job_run` / `work_item` table.
- `api/`: FastAPI routers, auth, templates.

## 4. Data architecture

### 4.1 Flow and layers (ADR-012)

```mermaid
flowchart TB
  A[Source APIs] -->|ingest jobs: fetch, hash, upsert| RAW[raw schema: one JSONB row per source record + content_hash + fetched_at + source_version]
  RAW -->|dbt staging models: types, renames, unit and name cleanup| STG[staging]
  STG -->|dbt intermediate: entity resolution, normalisation, change detection| INT[intermediate]
  INT -->|dbt marts| CORE[core: product, label_version, label_ingredient, formulation_change, article, study]
  CORE --> APP[app schema, Alembic: chunks + embeddings, claims, assessments, verdicts, workspaces]
  APP --> EVAL[eval schema: datasets, runs, metrics]
```

- **raw** is append-only and immutable: a new `content_hash` creates a new row; an unchanged record only updates `last_seen_at`. This gives incremental processing and a full audit trail.
- **dbt** owns staging, intermediate and core models plus their data tests (uniqueness, not-null, referential integrity, accepted values, freshness). Seeds hold the unit conversion table, ingredient synonym map and form map.
- **Alembic** owns the `app` and `eval` schemas, which the application writes to (embeddings, claims, verdicts). The boundary rule: dbt never writes `app`; the app never writes `core`.

### 4.2 Database design

```mermaid
erDiagram
  PRODUCT ||--o{ LABEL_VERSION : "has versions"
  LABEL_VERSION ||--o{ LABEL_INGREDIENT : declares
  LABEL_VERSION ||--o{ LABEL_STATEMENT : prints
  INGREDIENT ||--o{ LABEL_INGREDIENT : "is"
  INGREDIENT ||--o{ INGREDIENT_FORM : "has forms"
  PRODUCT ||--o{ FORMULATION_CHANGE : records
  ARTICLE ||--o{ CHUNK : "split into"
  ARTICLE ||--|| STUDY_PROFILE : "described by"
  CLAIM ||--o{ EVIDENCE_ITEM : "assessed with"
  CHUNK ||--o{ EVIDENCE_ITEM : cited
  CLAIM ||--o| VERDICT : "receives"
  LABEL_VERSION ||--o{ CLAIM : "source of (optional)"
  WORKSPACE ||--o{ PRIVATE_DOCUMENT : owns
  PRIVATE_DOCUMENT ||--o{ CHUNK : "split into"
```

Key tables (columns abbreviated):

| Table | Purpose and key columns |
| --- | --- |
| `core.product` | One row per NIH "same product" group (connected components over same-product links). `product_id`, `brand`, `canonical_name`, `link_basis` |
| `core.label_version` | One immutable row per DSLD label. `dsld_id`, `product_id`, `version_code`, `entry_date` (capture date, not change date), `off_market`, `serving_*`, `servings_per_container`, `content_hash`, `inferred_sequence` |
| `core.label_ingredient` | `dsld_id`, `ingredient_id`, `form_id`, `amount_raw`, `unit_raw`, `amount_mg` (normalised, null if not convertible), `in_blend`, `blend_amount_disclosed` |
| `core.formulation_change` | `product_id`, `from_dsld_id`, `to_dsld_id`, `change_type` (ingredient added/removed, amount, form, serving, servings, claim), `old_value`, `new_value`, `status` (`detected`, `confirmed`, `rejected`) |
| `core.article` | `pmcid`, `pmcid_version`, `pmid`, `doi`, `title`, `journal`, `pub_date`, `license_code`, `is_retracted`, `citation`, `screen_status` |
| `app.chunk` | `chunk_id`, `article_id` or `private_document_id`, `workspace_id` (null = public), `section`, `text`, `tsv tsvector`, `embedding vector(d)`, `embed_model_version` |
| `app.study_profile` | design, sample size, population (species, sex, training status, age band), intervention (ingredient, form, dose, duration), comparator, outcomes, funding, conflicts, limitations; each field with `value`, `evidence_span`, `extractor_version`, `review_status` |
| `app.claim` | `claim_id`, `origin` (`dsld`, `user`, `curated`, `synthetic`), `language`, `text`, `structured jsonb` (schema-validated), `schema_version`, `extractor_version` |
| `app.evidence_item` | `claim_id`, `chunk_id`, `stance` (supports, contradicts, inconclusive, indirect, irrelevant), `applicability jsonb` (per dimension), `evidence_level` |
| `app.verdict` | `claim_id`, `dsld_id` (label version), `verdict`, `rule_trace jsonb`, `explanation jsonb` (per language), `model_versions`, `prompt_versions`, `created_at` |
| `app.workspace`, `app.api_key`, `app.private_document` | Access control (ADR-015) |
| `app.job_run`, `app.work_item`, `app.failed_record` | Job state, retries, dead-letter records |

Personal data: DSLD `contacts` are never copied out of `raw`; article authors appear only inside the formatted `citation` string required for CC BY attribution.

### 4.3 Historical formulation tracking (Feature 9)

1. **Product grouping**: build graph edges from NIH "Image difference, same product" and "Package size difference, same product" links; each connected component is a product. "Flavor difference" links are kept as related products, not versions, because flavours change sweeteners and fillers by design.
2. **Ordering**: order labels in a product by version code where it parses (for example `V2` < `V12`), else by `entry_date`. The order is stored as `inferred_sequence` and always shown as inferred.
3. **Change detection**: compare consecutive versions on normalised ingredients (`ingredient_id`, `form_id`, `amount_mg`), serving size, servings per container and claim statements. A content hash per normalised formulation skips identical pairs cheaply.
4. **Confirmation**: detected changes enter a review queue; only `confirmed` changes are shown as changes. The UI says "label captured by NIH on [date]", never "reformulated on [date]".
5. **Selective re-processing**: a new label version re-runs only the work that depends on it (its claims, applicability, verdicts); the evidence index is untouched. This is the "selective re-embedding" story: chunks are re-embedded only when their text or the embedding model version changes.

Evaluation: precision and recall of change detection against 30-50 manually confirmed pairs (Data Readiness Report).

## 5. RAG architecture

### 5.1 Corpus and chunking

- **Discovery**: E-utilities searches per ingredient (with population and supplementation terms), then a CC BY / CC0 filter from PMC Cloud metadata (ADR-003), then a screening step: title/abstract rules plus an LLM relevance check that a human spot-checks. Animal and in-vitro studies are kept but tagged, so they become indirect evidence.
- **Chunking** follows JATS structure: abstract, introduction, methods, results, discussion, limitations; long sections are split into overlapping windows of about 300-500 tokens, and tables are kept as text with their captions. Each chunk inherits article metadata (ingredient tags, design, population, licence, retraction) for filtering.

### 5.2 Embedding strategy (ADR-017)

- **Candidate model**: BGE-M3 (MIT licence, about 568M parameters, 1024-dimension dense vectors, 100+ languages, 8k-token input). It suits cross-lingual retrieval because Arabic, French and Japanese queries embed into the same space as English passages, so one index serves all four languages.
- **Baselines to beat**: English-only embedding plus query translation; PostgreSQL full-text only.
- **Serving**: through Ollama if its BGE-M3 output matches the reference model on a sample; otherwise a small embedding job using the reference library. Decided after the Phase 3 hardware check.
- **Versioning**: `embed_model_version` on every chunk; changing the model re-embeds everything into a new column or table, then switches over (no mixed vectors in one index).

### 5.3 Retrieval strategy (ADR-017)

```mermaid
flowchart LR
  Q[Structured claim + query language] --> QB[Query builder]
  QB --> S1q[Support queries]
  QB --> S2q[Counter queries: null effect, no difference, adverse, population limits]
  S1q & S2q --> H[Hybrid search per query]
  H --> FT[Postgres full-text, English]
  H --> VEC[pgvector, cross-lingual]
  FT & VEC --> RRF[Reciprocal rank fusion]
  RRF --> F[Metadata filters: ingredient, human vs animal, design, not retracted, workspace]
  F --> RR[Optional reranker]
  RR --> POOL[Balanced evidence pool: supporting + contradicting + reviews]
```

- **Contradiction awareness**: every claim produces both support-seeking and counter-seeking queries from its structured fields (same intervention and outcome, opposite or null direction). The final pool reserves slots for each stance found, so supportive papers cannot crowd out contradicting ones. If no contradicting evidence is retrieved, the output says so; it does not invent disagreement.
- **Hybrid search** runs in one SQL query per sub-query: `ts_rank_cd` over a GIN-indexed `tsvector`, and cosine distance over the vector column, fused with reciprocal rank fusion. Language-specific full-text is not needed for an English corpus; non-English queries reach full-text through the structured claim's English ingredient and outcome terms.
- **Vector index**: start with exact search (the corpus is small, roughly 50,000-150,000 chunks), then add HNSW and measure recall@10 against exact search and P50/P95 latency at several `ef_search` values. HNSW is adopted only if exact search misses the latency budget.
- **Techniques kept only if they win** on the frozen set: query decomposition, reranking (candidate BGE-reranker-v2-m3, Apache-2.0), NLI-based stance and citation checks.

### 5.4 Scientific evidence assessment and verdicts (ADR-014)

The LLM classifies and explains; deterministic code decides.

1. **Stance**: for each retrieved passage, the LLM labels supports / contradicts / inconclusive / indirect / irrelevant for the specific structured claim, quoting the span it relied on. Quotes are verified to exist in the passage.
2. **Applicability** (Python): compares the study profile with the product and claim on ingredient identity, form, dose per day (after unit conversion), duration, population and outcome. Each dimension scores match, partial, mismatch or unknown.
3. **Evidence level** (Python): ingredient-level, formulation-level, exact-product, indirect (animal, in-vitro, different outcome or population) or insufficient.
4. **Verdict rules** (a versioned decision table in Python): combine stance, applicability, level and study design into Supported, Conditional support, Mixed evidence, Contradicted, Insufficient evidence or Unable to assess. Example rule: "Contradicted" needs at least one applicable human trial or review that contradicts, and no applicable supporting review; otherwise the strongest available label is "Mixed" or "Insufficient". Paper counts alone never decide.
5. **Explanation**: the LLM writes the explanation from the rule trace and cited spans only, in the user's language. Numbers are inserted from structured fields by template, then a checker compares every number in the text with the source fields.

The rule trace is stored with the verdict, so every verdict can be replayed and explained.

### 5.5 Multilingual processing

- Query side: the user's text is compiled into a structured claim (Feature 1) whose fields are normalised to English canonical terms; both the original-language text (vector search) and the canonical terms (full-text) are used.
- Answer side: explanations are generated in the selected language; citations stay in original form.
- Arabic UI: `dir="rtl"` and `lang` attributes, mirrored layout with CSS logical properties, and numerals kept as Western digits for doses so that values stay identical across languages.
- Validation per ADR-009: English and Arabic human-reviewed; French and Japanese machine-checked and labelled unvalidated.

## 6. Infrastructure architecture

### 6.1 Where things run

```mermaid
flowchart TB
  subgraph Windows host
    TF[Terraform] -->|creates| K8S
    KCTL[kubectl / kustomize]
    OLLH[Ollama on host, ADR-022]
    subgraph DDVM[Docker Desktop VM]
      DC[Docker Compose: inner dev loop]
      subgraph K8S[kind cluster, ADR-021]
        subgraph ns_app[namespace: supsci]
          API[api Deployment]
          JOBS[CronJobs and Jobs]
          PG[(postgres StatefulSet + PVC)]
        end
        subgraph ns_obs[namespace: observability]
          PROM[Prometheus]
          GRAF[Grafana]
        end
      end
    end
    GPU[RTX 2060, 6 GB]
    OLLH --> GPU
    K8S -->|host.docker.internal:11434| OLLH
  end
  GH[GitHub Actions] -->|build, test, push image| GHCR[(GitHub Container Registry)]
  GHCR -->|pull| K8S
```

### 6.2 Kubernetes vs Docker Compose

| Need | Docker Compose | Kubernetes (local) |
| --- | --- | --- |
| Run the stack quickly while coding | Best | Slower feedback |
| Scheduled jobs with history and no overlap | Needs an external scheduler | CronJob with `concurrencyPolicy`, history limits |
| Restart a crashed worker and retry failed work | `restart:` only | Job `backoffLimit`, restartPolicy, liveness probes |
| Isolate heavy embedding jobs from the API | Basic limits | Requests/limits, ResourceQuota per namespace, priority classes |
| Scale workers for a backfill | Manual | `parallelism` on a Job, `kubectl scale` |
| Zero-downtime API release | No | RollingUpdate with readiness probes |
| Declarative, reviewable environment | Partial | Manifests + Terraform plan |

Compose stays for daily development (ADR-013). Kubernetes is the deployment target and is where the reliability experiments run. A single-machine cluster demonstrates scheduling, isolation, recovery and rollout mechanics, not real high availability; the docs will say so.

Experiments that show its value (each measured and written up):

1. Kill an `enrich` pod mid-batch: the Job reschedules it and the work queue resumes with no duplicate embeddings.
2. Run an embedding backfill while load-testing the API: with requests/limits and a lower priority class, API P95 latency stays within budget; without them it degrades.
3. Rolling update of `api` under load with zero failed requests (readiness probe gates traffic).
4. CronJob overlap: a long ingestion run is not started twice.
5. Postgres pod deletion: data survives on the PersistentVolume; jobs retry until the database is back.

### 6.3 Terraform vs manifests (ADR-019)

| Layer | Tool | Contents |
| --- | --- | --- |
| Cluster | Terraform (local cluster provider, chosen with the distribution in Phase 3) | Cluster, node config, port mappings, local registry if needed |
| Platform | Terraform (`kubernetes` and `helm` providers) | Namespaces, ResourceQuotas, LimitRanges, NetworkPolicies, PriorityClasses, Secrets bootstrap, Prometheus/Grafana Helm release |
| Application | Kustomize manifests in `deploy/` | Deployments, StatefulSet, Services, CronJobs, Jobs, ConfigMaps, probes |

Reasoning: Terraform manages long-lived infrastructure whose drift matters (`terraform plan` shows a changed quota or a deleted namespace); application releases change often and fit declarative manifests and image tags. Each object has exactly one owner, so the two tools never fight over the same resource. Terraform state stays local (`*.tfstate` is git-ignored) with separate `dev` and `demo` workspaces for environment isolation. Drift detection: a `make drift` target runs `terraform plan -detailed-exitcode`; the demo edits a quota with kubectl and shows Terraform catching it.

### 6.4 Security architecture (ADR-015)

- **Access control**: two scopes of documents. Public scientific chunks have `workspace_id = NULL`; private workspace documents carry a `workspace_id`. PostgreSQL row-level security enforces visibility: the API sets `app.workspace_id` per transaction from the caller's API key, and policies allow `workspace_id IS NULL OR workspace_id = current_setting('app.workspace_id')`. The application role cannot bypass RLS. Leakage tests query as workspace A for workspace B's planted canary text, through search, verdicts and explanations.
- **Authentication**: API keys per user, stored as hashes, mapped to one workspace. No external identity provider (deliberately limited scope).
- **Prompt injection**: retrieved text and private documents are passed as quoted data with fixed instructions; the LLM's outputs are schema-validated; it has no tools and no write access. A red-team set of injected documents is part of evaluation.
- **Input validation**: Pydantic models on every endpoint; size limits on pasted claims and uploads (text and PDF only).
- **Secrets**: Kubernetes Secrets created by Terraform from local, git-ignored values; nothing secret in images or the repository.
- **Logging restrictions**: no raw private-document text or full prompts in logs; request IDs, sizes and hashes instead.
- **Network**: NetworkPolicies allow only api and jobs to reach Postgres and Ollama; egress from jobs limited to the source hosts.

### 6.5 CI/CD

GitHub Actions on every push and pull request:

1. Lint and type-check (Ruff, a type checker chosen in Phase 4).
2. Unit tests (domain logic, parsers, rules) and contract tests for LLM calls using recorded responses.
3. Integration tests against a PostgreSQL + pgvector service container: Alembic migrations, `dbt build` on fixture data, hybrid search SQL, RLS leakage tests.
4. Infrastructure checks: `terraform fmt -check`, `terraform validate`, `kustomize build` plus schema validation of the manifests.
5. Build the image; on `main`, push to GitHub Container Registry (free for this use).

Model-dependent evaluation runs locally (no GPU in CI) and commits its result files; CI checks that committed results match the current dataset and code versions. Deployment to the local cluster is a local `make deploy` (CI cannot reach a cluster on the PC). Private-repo Actions minutes are limited, so heavy jobs run only on `main` until the repo is public.

### 6.6 Observability (ADR-018)

- **Metrics**: the API and jobs expose Prometheus metrics: request latency histograms (P50/P95), error rates, retrieval stage timings, LLM calls with input/output tokens and inference seconds, embedding throughput, job durations, retries and failed records. Node and pod CPU/RAM come from the cluster's metrics; GPU metrics only if the Phase 3 hardware allows.
- **Dashboards**: Grafana with three boards: API, jobs and data pipeline, LLM and retrieval.
- **Logs**: structured JSON to stdout with request and job-run IDs, read with kubectl. A log store (Loki) is deferred until a question needs it.
- **Tracing**: OpenTelemetry deferred; a request touches only api, Postgres and Ollama, so metrics with stage timings answer the same questions more cheaply.
- **Compute accounting**: tokens and inference seconds per request and per job, in place of money cost.

## 7. Failure handling

| Failure | Handling |
| --- | --- |
| Source API errors or throttling | Exponential backoff with jitter, request spacing (DSLD limits are undocumented), resumable cursors per run |
| Malformed source record | Stored in `app.failed_record` with error and payload hash; the run continues; a data-quality test fails if the failure rate exceeds a threshold |
| Worker crash mid-batch | `work_item` rows are claimed with `SELECT ... FOR UPDATE SKIP LOCKED` and a lease; expired leases are reclaimed; writes are upserts keyed on natural keys, so re-runs are idempotent |
| LLM returns invalid JSON or invented fields | Schema validation; one constrained retry; then the field is stored as unknown with an error flag |
| Ollama unavailable | Jobs back off and retry; the API returns cached verdicts or a clear "assessment unavailable" |
| Database restart | Probes fail and pods restart; jobs retry; data persists on the volume |
| Bad deploy | Readiness probe blocks traffic; `kubectl rollout undo` |
| Data regression | dbt tests and freshness checks fail the pipeline before marts are rebuilt |

## 8. Evaluation framework

Built as code (`supsci jobs evaluate`), with datasets versioned in `eval/` and results in the `eval` schema and committed JSON summaries. Detailed in `docs/evaluation.md` at Phase 5.

| Area | Baseline | Metrics |
| --- | --- | --- |
| Data pipeline | Raw counts | Completeness, uniqueness, referential integrity, freshness; ingredient normalisation accuracy and unit conversion accuracy on a labelled sample; change detection precision/recall on confirmed pairs |
| Claim extraction | Rule-based extractor | Schema validity, field precision/recall/F1, numeric accuracy, unsupported-field rate, missing-info handling |
| Retrieval | Full-text only; dense only | Recall@K, precision@K, nDCG, contradicting-evidence recall, latency, per language |
| Answers and verdicts | Retrieval + LLM summary without rules | Citation correctness and completeness, quote verification, numeric consistency, unsupported-verdict rate, abstention accuracy, cross-language verdict agreement |
| Infrastructure | Compose | P50/P95 latency, throughput, tokens/s, CPU/RAM/GPU, recovery time after a pod kill, rollout errors |
| Security | None | Cross-workspace leakage (target zero), injection success rate |

Rules: a frozen test split that is never used for tuning; every item marked synthetic, human-reviewed or independently validated; targets are set after baselines.

## 9. Testing strategy

| Level | Examples | Where |
| --- | --- | --- |
| Unit | Unit conversion, version-code ordering, applicability rules, verdict decision table | CI |
| Data tests | dbt tests on staging and marts; Great-Expectations-style thresholds as dbt tests | CI on fixtures, full on each pipeline run |
| Contract | LLM prompt + schema with recorded responses; source clients against recorded payloads | CI |
| Integration | Migrations, hybrid search SQL, RLS policies, job idempotency (run twice, compare) | CI with Postgres service container |
| Evaluation | Section 8 suites | Local |
| Infrastructure | `terraform validate`, manifest validation; chaos experiments (section 6.2) | CI / local |

## 10. Repository structure

```
supplement-science/
  README.md
  docs/                  architecture, decisions, data, evaluation, scope
  src/supsci/            sources/ domain/ llm/ retrieval/ jobs/ api/ (templates, static)
  prompts/               versioned prompt templates
  dbt/                   models/{staging,intermediate,core}, seeds/, tests/
  migrations/            Alembic (app and eval schemas)
  eval/                  datasets (dev and frozen), labelling guide, results/
  tests/                 unit/ integration/ contract/
  deploy/                kustomize/{base,overlays/dev,overlays/demo}
  infra/terraform/       cluster/ platform/ envs/
  compose.yaml           inner dev loop
  Dockerfile, Makefile, pyproject.toml
  .github/workflows/
```

## 11. Component classification

| Component | Class |
| --- | --- |
| Label pipeline, dbt models, claim compiler, hybrid retrieval, verdict engine, Postgres + pgvector, Ollama, FastAPI + UI, RLS access control, Kubernetes + Terraform, CI, Prometheus + Grafana, evaluation suites | Mandatory |
| Reranker, query decomposition, NLI checks, HNSW index | Optional: adopted only if evaluation shows a gain |
| Loki, OpenTelemetry tracing, Airflow, Helm charts for the app, separate vector database, CloudNativePG operator | Deferred: only on demonstrated need |

## 12. Implementation phases and complexity

Milestones follow this order, following ADR-004:

1. Repo skeleton, Compose stack, Postgres + pgvector, CI basics.
2. Creatine slice: label ingestion → dbt models → article ingestion → chunk/embed → full-text + vector retrieval → claim extraction → rules-based verdict → minimal UI. Baselines measured.
3. Evaluation harness and frozen creatine set.
4. Widen to all shortlisted ingredients; normalisation hardening.
5. Contradiction-aware retrieval, reranking and stance experiments.
6. Multilingual UI and evaluation.
7. Historical tracking (ADR-010).
8. Kubernetes + Terraform deployment, observability, reliability experiments.
9. Access control with private workspaces, security tests.
10. Documentation, demo, article.

| Area | Complexity | Critical dependency |
| --- | --- | --- |
| Normalisation of units, forms, servings | High | Seed tables curated by hand |
| Study profile extraction quality | High | Local model size (Phase 3) |
| Contradiction-aware retrieval and its evaluation | High | Human-labelled stance set |
| Verdict rules | Medium | Rule table reviewed against the evaluation set |
| Kubernetes + Terraform on Docker Desktop | Medium | kind provider maturity; memory cap (ADR-021) |
| Multilingual answers | Medium | Model quality in Arabic and Japanese |
| Historical tracking | Medium | Manual confirmation workload |

## 13. Open for Phase 3

- Local LLM family and size; whether Ollama runs inside the cluster (needs GPU passthrough) or on the host.
- Embedding serving path for BGE-M3 and whether a reranker fits in memory.
- Kubernetes distribution (kind, k3d or minikube) and the matching Terraform provider.
- Resource budget per namespace.
