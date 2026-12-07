# Milestone plan

Phase 5 proposal, 2026-12-07. Status: **proposed, waiting for Mohamed's approval.** Nothing in Phase 6 starts until this plan is approved, and each milestone below then needs its own go-ahead.

**In one paragraph.** Phase 6 is split into twelve milestones (M0 to M11) that follow ADR-004: a skeleton first, then the creatine slice end to end, then the evaluation harness that every later change is measured against, then widening, advanced retrieval, languages, history, Kubernetes, access control and the final write-up. Each milestone ends with a demo, a short quiz for Mohamed, updated docs and a gate. Targets are only set after baselines exist (section 4); until then acceptance criteria are about things working and being measured, not about hitting numbers.

## 1. How every milestone works

1. **Kick-off:** Claude restates the milestone, lists files to be created and asks about anything unclear. Planned tooling for the milestone (`docs/tooling.md`) is proposed with its diff at this point, never installed silently.
2. **Build:** small commits on a branch `m<N>-<name>`, tests written with the code, docs updated in the same change.
3. **Explain:** every important new file comes with the walkthrough required by `CLAUDE.md` (what, why, how it connects, syntax, alternatives, failure modes, how to test, interview answer).
4. **Verify:** acceptance criteria checked with commands Mohamed can rerun; results written down, never estimated.
5. **Quiz:** 3-5 questions on the milestone; Mohamed answers first, Claude evaluates, then gives its own answer.
6. **Gate:** pull request with the demo, results and quiz notes; Mohamed merges it and approves the next milestone.

Definition of done for every milestone: CI green, docs updated (`status.md` plus the doc for the area), no secrets or data in git, and the milestone runnable from a clean clone with the commands in the README.

## 2. Milestones

| # | Milestone | Main result | Depends on |
| --- | --- | --- | --- |
| M0 | Skeleton | Repo layout, Python package, Compose stack with Postgres + pgvector, CI basics | Phase 4 |
| M1 | Model benchmark | Main LLM chosen from 2-3 candidates; BGE-M3 via Ollama checked against the reference model | M0 |
| M2 | Creatine slice: data | DSLD labels and CC BY articles for creatine in `raw`, dbt models to `core`, chunks embedded | M0 |
| M3 | Creatine slice: assessment | Claim extraction, hybrid retrieval, rules-based verdict, minimal UI; baselines measured | M1, M2 |
| M4 | Evaluation harness | `supsci jobs evaluate`, labelled dev and frozen creatine sets, first targets proposed | M3 |
| M5 | Widen ingredients | All 8 shortlisted groups; normalisation hardening; comparison view (Feature 4) | M4 |
| M6 | Evidence review | Contradiction-aware retrieval, study profiles, evidence levels; reranker and HNSW experiments | M5 |
| M7 | Multilingual | Arabic (RTL), French, Japanese UI and answers; per-language evaluation (ADR-009) | M6 |
| M8 | Historical tracking | Product grouping, version ordering, change detection with review queue (Feature 9) | M5 |
| M9 | Kubernetes platform | Terraform kind cluster and platform, Kustomize app, Prometheus + Grafana, reliability experiments | M6 |
| M10 | Access control | Workspaces with RLS, private documents, leakage and injection tests | M9 |
| M11 | Release | README, architecture walkthrough, demo script, results write-up, repo made public if Mohamed agrees | All |

M7 and M8 are independent of each other and can swap order. M9 can start after M6 if Kubernetes work is more urgent than languages or history.

### M0. Skeleton

- **Goal:** an empty but runnable project that every later milestone builds on.
- **Deliverables:** layout from architecture section 10; `pyproject.toml` with uv lock (Python 3.13); `supsci` CLI stub; `compose.yaml` with `supsci-postgres` (`pgvector/pgvector:pg17`, host port 55432, named volume `supsci-pgdata`, network `supsci-net`); Alembic with an empty `app` schema; dbt project skeleton connected to the Compose database; Ruff, type checker and pytest wired up (ADR-024); GitHub Actions running lint, type check and unit tests; `.env.example`; README quick start in PowerShell.
- **Acceptance:** `docker compose up -d` then `uv run pytest` passes on a clean clone; `CREATE EXTENSION vector` succeeds through Alembic; `dbt debug` connects; CI green on the PR; no container, volume or network name collides with the other project's (all prefixed `supsci-`).
- **Quiz topics:** uv lock vs requirements file; what a Compose named volume protects; why the DB is on 55432; what Alembic and dbt each own (ADR-012).

### M1. Model benchmark

- **Goal:** choose the main LLM with measurements, as ADR-022 requires.
- **Deliverables:** a small benchmark script (`supsci bench llm`), 30-40 hand-checked creatine claims and passages as a benchmark set (development only, never the frozen set), results in `docs/evaluation.md`.
- **Candidates:** `qwen3.5:4b` (installed), plus one or two 3-4B models with permissive licences chosen at kick-off.
- **Measured per candidate:** JSON-schema validity rate, field accuracy on the benchmark set, Arabic and English output quality (Mohamed reviews), French and Japanese back-translation check, tokens per second, P95 latency, peak GPU temperature at full GPU and with a GPU-layer limit.
- **Also:** BGE-M3 via Ollama compared with the reference implementation on 200 passages (cosine similarity of the two vectors per passage); the result decides the embedding serving path (ADR-017).
- **Acceptance:** one model selected with its numbers recorded; the embedding path decided; a new ADR records both.
- **Quiz topics:** what 4-bit quantisation trades away; why JSON validity matters more than fluency here; reading `ollama ps`.

### M2. Creatine slice: data

- **Goal:** real creatine data flowing from sources to modelled tables, incrementally.
- **Deliverables:** `sources/` clients for DSLD, E-utilities, PMC Cloud and Crossref with retry and throttling; `ingest-labels` and `ingest-articles` jobs over `job_run` / `work_item`; `raw` tables with `content_hash`; dbt staging, intermediate and core models for labels and articles; seeds for units, serving units, ingredient synonyms and forms; screening rules plus LLM relevance check; JATS-aware chunking; `enrich` job embedding chunks with BGE-M3.
- **Data size:** about 300-500 creatine labels and about 300 relevant CC BY articles (Data Readiness Report).
- **Acceptance:** a second ingestion run adds no duplicate rows and only touches changed records (shown with counts); a crashed `enrich` run resumes without duplicate embeddings; dbt tests pass (unique, not null, relationships, accepted values); unit normalisation checked by hand on 100 label ingredients with the error count recorded; `failed_record` captures malformed records instead of stopping the run; DSLD contacts never leave `raw`.
- **Quiz topics:** idempotency and content hashes; `FOR UPDATE SKIP LOCKED`; dbt staging vs intermediate vs core; why screening needs a human spot check.

### M3. Creatine slice: assessment

- **Goal:** the first end-to-end verdict, with baselines.
- **Deliverables:** claim compiler (LLM with JSON schema, plus a rule-based baseline extractor); hybrid search SQL (full-text + exact vector search + RRF) with metadata filters; stance classification with quote verification; applicability and evidence-level code in `domain/`; verdict decision table v1 (agreed with Mohamed before coding); explanation in English with the number checker; minimal FastAPI + Jinja2 + HTMX page to paste a claim or pick a label and see the verdict with citations.
- **Baselines measured:** rule-based vs LLM claim extraction; full-text only vs dense only vs hybrid retrieval; "retrieval + LLM summary without rules" vs the rules engine.
- **Acceptance:** 20 creatine claims run end to end and every verdict shows its rule trace, cited passages and label version; quotes that do not exist in the passage are rejected; numbers in explanations match source fields (checker passes); "Unable to assess" is returned when evidence is missing; baseline numbers recorded on the dev set.
- **Quiz topics:** RRF by hand on two short lists; why the LLM never picks the verdict (ADR-014); what the number checker catches and misses.

### M4. Evaluation harness

- **Goal:** a frozen, honest yardstick before any optimisation.
- **Deliverables:** `supsci jobs evaluate --suite <name>` for extraction, retrieval and verdict suites; `eval/` datasets with labelling guide; dev and frozen splits for creatine; results stored in the `eval` schema and committed JSON summaries; CI check that committed results match dataset and code versions; first targets proposed from baselines (section 4).
- **Labelling work for Mohamed:** about 60-80 creatine claims with structured fields and expected verdicts, and relevance/stance labels for their top retrieved passages. Claude drafts, Mohamed reviews; every item is tagged synthetic, human-reviewed or independently validated (`docs/evaluation.md`).
- **Acceptance:** the same code and data give the same scores twice; the frozen split is hashed and any change to it fails CI; targets approved by Mohamed and recorded in `docs/evaluation.md`.
- **Quiz topics:** why a frozen split; precision vs recall vs nDCG; what inter-annotator agreement would add and why we cannot have it for French and Japanese.

### M5. Widen ingredients

- **Goal:** the full shortlist with robust normalisation.
- **Deliverables:** ingestion for caffeine, beta-alanine, citrulline, BCAAs, EAAs, whey and plant protein, pre-workout blends (1,500-3,000 labels, 800-1,500 relevant articles); proprietary-blend handling (disclosed totals, undisclosed amounts stay unknown); comparison view with user-entered prices and unit cost (Feature 4); dev and frozen evaluation sets widened to 150-250 claims.
- **Acceptance:** normalisation accuracy on a new 200-row hand-checked sample recorded and meeting the M4 target; blends never get invented per-ingredient amounts; extraction and verdict suites run per ingredient with no regression on creatine beyond the agreed tolerance.
- **Quiz topics:** why a blend's per-ingredient dose is unknown, not zero; unit cost maths; a normalisation bug and how the dbt tests catch it.

### M6. Evidence review

- **Goal:** Features 3, 6 and 7 at full strength, with each technique justified by evaluation.
- **Deliverables:** support and counter queries per claim with balanced evidence pool; study profile extraction with evidence spans (Feature 6); evidence levels (Feature 7); experiments, each on the frozen set: reranker (BGE-reranker-v2-m3, if it fits in memory), query decomposition, HNSW vs exact search at several `ef_search` values; retraction flags from Crossref.
- **Acceptance:** contradicting-evidence recall reported against the M3 baseline; each experiment either adopted with its gain recorded or dropped with its result recorded; "no contradicting evidence retrieved" is shown as such, never invented; retracted articles never support a verdict.
- **Quiz topics:** why paper counts never decide; HNSW recall vs latency; what a study profile field with no evidence span means.

### M7. Multilingual

- **Goal:** Feature 5 with honest validation (ADR-009).
- **Deliverables:** UI in English, Arabic (RTL, logical CSS properties, Western digits for doses), French and Japanese; explanations in the selected language; per-language evaluation suite; back-translation, numeric consistency and second-model checks for French and Japanese.
- **Acceptance:** Arabic and English verdict explanations reviewed by Mohamed on the frozen set; cross-language verdict agreement reported; French or Japanese removed through a new ADR if they fail their checks; unvalidated languages labelled as such in the UI.
- **Quiz topics:** why one shared index works across languages; what back-translation can and cannot prove; RTL layout pitfalls.

### M8. Historical tracking

- **Goal:** Feature 9 as approved in ADR-010.
- **Deliverables:** product grouping from NIH same-product links; inferred version order; change detection in dbt; review queue with `detected`, `confirmed`, `rejected`; UI that says "label captured by NIH on [date]"; selective re-processing of dependent claims and verdicts when a new label version arrives.
- **Acceptance:** precision and recall of change detection against 30-50 hand-confirmed pairs recorded; a new label version re-runs only its own claims and verdicts (shown with job counts); no screen states a reformulation date.
- **Quiz topics:** connected components; why capture dates are not change dates; selective re-embedding.

### M9. Kubernetes platform

- **Goal:** the deployment target and the reliability story, within the 10 GB Docker cap.
- **Deliverables:** Terraform for the kind cluster and platform (namespaces, quotas, limit ranges, priority classes, network policies, secrets bootstrap, Prometheus + Grafana via Helm provider), with `dev` and `demo` workspaces; Kustomize base and overlays for api, jobs, postgres StatefulSet; probes; three Grafana boards; image build and push to GHCR in CI; `make deploy` and `make drift`.
- **Experiments (architecture 6.2):** pod kill mid-batch, backfill under API load with and without limits, rolling update under load, CronJob overlap, Postgres pod deletion; each measured and written up.
- **Acceptance:** `terraform plan` clean after apply; drift demo caught by `make drift`; the five experiments run with recorded results; Docker memory stays under the cap during the load test (measured); docs state that a one-node cluster is not high availability.
- **Pre-check:** free RAM is low (5 GB at validation); M9 starts with a memory check and Compose stopped while kind runs.
- **Quiz topics:** Terraform vs Kustomize ownership (ADR-019); requests vs limits; readiness vs liveness probes; why Ollama stays on the host (ADR-022).

### M10. Access control

- **Goal:** a limited but real access-control scenario (ADR-015).
- **Deliverables:** workspaces and hashed API keys; RLS policies with `app.workspace_id` per transaction; private document upload (text and PDF) chunked into the same index; leakage tests with planted canaries; prompt-injection red-team set; logging restrictions checked.
- **Acceptance:** zero cross-workspace leaks across search, verdicts and explanations in the test suite; the application role cannot bypass RLS (tested); injection success rate measured and reported; no private text in logs (tested).
- **Quiz topics:** how RLS policies are evaluated; why the app role must not own the tables; an injection that schema validation stops and one it does not.

### M11. Release

- **Goal:** something Mohamed can show and explain.
- **Deliverables:** README with architecture diagram and quick start; results page built from committed evaluation summaries; demo script (about 10 minutes); limitations section; licence and data attribution (CC BY citations, DSLD CC0); final quiz across the whole system; optional public repo after a secrets and history check.
- **Acceptance:** a clean clone on the laptop reaches a working demo with the README alone; every number in the README links to a committed result file.

## 3. Risks and how the plan handles them

| Risk | Effect | Handling |
| --- | --- | --- |
| Low free RAM (5 GB at validation) | Cluster and Compose cannot run together | Run one at a time; M9 starts with a memory check; close heavy apps |
| 6 GB VRAM, model + BGE-M3 nearly full | Partial CPU offload, slower batches | One large model at a time in batch jobs; measured in M1 |
| Laptop thermals | Throttling during long batches | GPU log and 80 °C pause rule from M1 onwards |
| Labelling workload on Mohamed | Evaluation sets slow to grow | Claude drafts labels, Mohamed reviews; sets grow per milestone, not all at once |
| Open-access gap (~60-75% of trials not CC BY) | Missing evidence | Shown as "not retrieved", never as "refuted"; metadata kept for the rest |
| DSLD rate limits undocumented | Ingestion blocked | Throttle and back off; resumable cursors |
| ODS and Retraction Watch terms unconfirmed | Cannot use those sources | ODS used only as a manual sanity check; retraction flags from PMC metadata until Crossref terms are confirmed |
| kind provider on Windows | Terraform friction | Smoke-tested in M9 first; fall back to a documented `kind` CLI step wrapped by Terraform `local-exec` only with approval |

## 4. Targets

Scope gives provisional targets (85% Recall@10, 85% extraction F1, 95% citation correctness). They are **not** adopted yet. M3 measures baselines, M4 proposes targets from them, and Mohamed approves them. Until then milestones are judged on working behaviour and recorded measurements.

## 5. Decisions this plan needs

| Decision | Proposed | Where |
| --- | --- | --- |
| Python toolchain | uv, Ruff, Pyright, pytest | [ADR-024](decisions/ADR-024-python-toolchain.md) (proposed) |
| Repository location | `C:\Users\Mohamed\Desktop\PROJECTS\portfolio\Supplement_Science` | [ADR-023](decisions/ADR-023-repo-location.md) (proposed) |
| Main LLM and embedding serving path | After M1 | New ADR in M1 |
| Verdict decision table v1 | Agreed with Mohamed at M3 kick-off | `docs/evaluation.md` and code |
| Evaluation targets | After M4 baselines | `docs/evaluation.md` |
