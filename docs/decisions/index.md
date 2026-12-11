# Decision register

One ADR per significant decision. An approved ADR is never edited to change its decision; a new ADR supersedes it.

| ID | Decision | Selected | Status | Depends on |
| --- | --- | --- | --- | --- |
| [ADR-001](ADR-001-claim-sources.md) | Sources of assessable claims | DSLD statements + user-pasted claims + human-written curated set; AI claims only for development | Approved 2026-12-07 | Phase 1 claim count |
| [ADR-002](ADR-002-history-fallback.md) | Feature 9 if DSLD has no version lineage | Stretch goal | Superseded by ADR-010 | Phase 1 lineage check |
| [ADR-003](ADR-003-research-licence.md) | Scientific full-text licences | CC BY and CC0 only; metadata for the rest | Approved 2026-12-07 | None |
| [ADR-004](ADR-004-vertical-slice.md) | Delivery approach | Creatine vertical slice first | Approved 2026-12-07 | None |
| [ADR-005](ADR-005-ingredient-shortlist.md) | Phase 1 ingredient shortlist | 8 ingredient groups incl. pre-workout blends | Approved 2026-12-07 | Phase 1 coverage |
| [ADR-006](ADR-006-repository.md) | Repository | Private GitHub repo, public later; clone location superseded by ADR-020 | Approved 2026-12-07 | None |
| [ADR-007](ADR-007-documentation-structure.md) | Documentation structure | README + docs/ folder | Approved 2026-12-07 | ADR-006 |
| [ADR-008](ADR-008-phase1-sampling.md) | Phase 1 sampling location | Disposable cloud workspace | Approved 2026-12-07 | None |
| [ADR-009](ADR-009-language-validation.md) | French and Japanese validation | Machine-checked, labelled unvalidated, cut if weak | Superseded by ADR-026 | Evaluation framework |
| [ADR-010](ADR-010-history-in-scope.md) | Feature 9 scope after Phase 1 | Core scope; NIH same-product links, inferred order labelled | Approved 2026-12-07 | Data Readiness Report |
| [ADR-011](ADR-011-modular-monolith.md) | Application shape | Modular monolith: one image, separate API and job workloads | Approved 2026-12-07 | Phase 2 review |
| [ADR-012](ADR-012-data-layers.md) | Data layers and modelling | JSONB raw snapshots; dbt core models; Alembic app schema | Approved 2026-12-07 | Phase 2 review |
| [ADR-013](ADR-013-orchestration.md) | Scheduling and job recovery | K8s CronJobs/Jobs + Postgres work queue; Compose for dev | Approved, K8s part not implemented | Phase 2 review |
| [ADR-014](ADR-014-verdict-engine.md) | Verdict engine | Deterministic rules; LLM extracts, classifies, explains | Superseded by ADR-026 | Phase 2 review |
| [ADR-015](ADR-015-access-control.md) | Access control | Workspaces with Postgres row-level security | Approved, not implemented | Phase 2 review |
| [ADR-016](ADR-016-ui-stack.md) | UI stack | FastAPI + Jinja2 + HTMX | Approved 2026-12-07 | Phase 2 review |
| [ADR-017](ADR-017-retrieval-embeddings.md) | Retrieval and embeddings | Postgres full-text + pgvector, RRF; BGE-M3 candidate | Approved 2026-12-07 | Phase 2 review |
| [ADR-018](ADR-018-observability.md) | Observability | Prometheus + Grafana, JSON logs; tracing deferred | Approved, not implemented | Phase 2 review |
| [ADR-019](ADR-019-terraform-boundary.md) | Terraform vs manifests | Terraform: cluster + platform; Kustomize: app | Narrowed by ADR-027 (implemented in reduced form) | Phase 2 review |
| [ADR-020](ADR-020-windows-native-dev.md) | Development environment | Windows + Docker Desktop, no Linux distro; repo on D: | Approved 2026-12-07 | Environment Readiness Report |
| [ADR-021](ADR-021-kind-cluster.md) | Local Kubernetes | kind on Docker Desktop, created by Terraform | Narrowed by ADR-027 (implemented in reduced form) | Environment Readiness Report |
| [ADR-022](ADR-022-ollama-on-host.md) | Model serving | Ollama on Windows host; 3-4B model; thermal limits | Approved 2026-12-07 | Environment Readiness Report |
| [ADR-023](ADR-023-repo-location.md) | Repository location | GitHub master, PC folder runs the code, shared folder holds a refreshed copy | Approved 2026-12-07 | Phase 4 change |
| [ADR-024](ADR-024-python-toolchain.md) | Python toolchain | uv, Ruff, Pyright, pytest | Approved 2026-12-07 | ADR-020 |
| [ADR-025](ADR-025-main-llm.md) | Main LLM | qwen3.5:4b; full GPU interactive, half GPU for batch jobs | Approved 2026-12-07 | M1 benchmark |
| [ADR-026](ADR-026-research-platform.md) | Product scope | Research and product intelligence platform; verdicts and multilingual removed | Approved 2026-12-11 | Verdict accuracy results |
| [ADR-027](ADR-027-local-kubernetes.md) | Local deployment | App image on kind; Terraform Kubernetes provider; DB in Compose, Ollama on host | Approved 2026-12-11 | ADR-019, ADR-021 |

## Deferred decisions

| Decision | Waits for |
| --- | --- |
| Evaluation targets | Baselines in implementation |
| Embedding serving path (Ollama BGE-M3 vs reference) | M1 check, waiting for download approval |
| Reranker, HNSW | Milestone M6 experiments |
