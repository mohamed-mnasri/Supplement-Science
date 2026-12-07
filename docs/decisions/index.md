# Decision register

One ADR per significant decision. An approved ADR is never edited to change its decision; a new ADR supersedes it.

| ID | Decision | Selected | Status | Depends on |
| --- | --- | --- | --- | --- |
| [ADR-001](ADR-001-claim-sources.md) | Sources of assessable claims | DSLD statements + user-pasted claims + human-written curated set; AI claims only for development | Approved 2026-12-07 | Phase 1 claim count |
| [ADR-002](ADR-002-history-fallback.md) | Feature 9 if DSLD has no version lineage | Stretch goal | Superseded by ADR-010 | Phase 1 lineage check |
| [ADR-003](ADR-003-research-licence.md) | Scientific full-text licences | CC BY and CC0 only; metadata for the rest | Approved 2026-12-07 | None |
| [ADR-004](ADR-004-vertical-slice.md) | Delivery approach | Creatine vertical slice first | Approved 2026-12-07 | None |
| [ADR-005](ADR-005-ingredient-shortlist.md) | Phase 1 ingredient shortlist | 8 ingredient groups incl. pre-workout blends | Approved 2026-12-07 | Phase 1 coverage |
| [ADR-006](ADR-006-repository.md) | Repository | Private GitHub repo, public later; WSL2 clone | Approved 2026-12-07 | None |
| [ADR-007](ADR-007-documentation-structure.md) | Documentation structure | CLAUDE.md + docs/ folder | Approved 2026-12-07 | ADR-006 |
| [ADR-008](ADR-008-phase1-sampling.md) | Phase 1 sampling location | Claude's cloud workspace | Approved 2026-12-07 | None |
| [ADR-009](ADR-009-language-validation.md) | French and Japanese validation | Machine-checked, labelled unvalidated, cut if weak | Approved 2026-12-07 | Evaluation framework |
| [ADR-010](ADR-010-history-in-scope.md) | Feature 9 scope after Phase 1 | Core scope; NIH same-product links, inferred order labelled | Approved 2026-12-07 | Data Readiness Report |
| [ADR-011](ADR-011-modular-monolith.md) | Application shape | Modular monolith: one image, separate API and job workloads | Proposed 2026-12-07 | Phase 2 review |
| [ADR-012](ADR-012-data-layers.md) | Data layers and modelling | JSONB raw snapshots; dbt core models; Alembic app schema | Proposed 2026-12-07 | Phase 2 review |
| [ADR-013](ADR-013-orchestration.md) | Scheduling and job recovery | K8s CronJobs/Jobs + Postgres work queue; Compose for dev | Proposed 2026-12-07 | Phase 2 review |
| [ADR-014](ADR-014-verdict-engine.md) | Verdict engine | Deterministic rules; LLM extracts, classifies, explains | Proposed 2026-12-07 | Phase 2 review |
| [ADR-015](ADR-015-access-control.md) | Access control | Workspaces with Postgres row-level security | Proposed 2026-12-07 | Phase 2 review |
| [ADR-016](ADR-016-ui-stack.md) | UI stack | FastAPI + Jinja2 + HTMX | Proposed 2026-12-07 | Phase 2 review |
| [ADR-017](ADR-017-retrieval-embeddings.md) | Retrieval and embeddings | Postgres full-text + pgvector, RRF; BGE-M3 candidate | Proposed 2026-12-07 | Phase 2 review |
| [ADR-018](ADR-018-observability.md) | Observability | Prometheus + Grafana, JSON logs; tracing deferred | Proposed 2026-12-07 | Phase 2 review |
| [ADR-019](ADR-019-terraform-boundary.md) | Terraform vs manifests | Terraform: cluster + platform; Kustomize: app | Proposed 2026-12-07 | Phase 2 review |

## Deferred decisions

| Decision | Waits for |
| --- | --- |
| Evaluation targets | Baselines in implementation |
| Local LLM, embedding model, reranker | Phase 3 hardware check |
| Kubernetes distribution; where Ollama runs | Phase 3 |
| Type checker, dependency manager, exact tool versions | Phase 4 |
