# Decision register

One ADR per significant decision. An approved ADR is never edited to change its decision; a new ADR supersedes it.

| ID | Decision | Selected | Status | Depends on |
| --- | --- | --- | --- | --- |
| [ADR-001](ADR-001-claim-sources.md) | Sources of assessable claims | DSLD statements + user-pasted claims + human-written curated set; AI claims only for development | Approved 2026-12-07 | Phase 1 claim count |
| [ADR-002](ADR-002-history-fallback.md) | Feature 9 if DSLD has no version lineage | Stretch goal | Approved 2026-12-07 | Phase 1 lineage check |
| [ADR-003](ADR-003-research-licence.md) | Scientific full-text licences | CC BY and CC0 only; metadata for the rest | Approved 2026-12-07 | None |
| [ADR-004](ADR-004-vertical-slice.md) | Delivery approach | Creatine vertical slice first | Approved 2026-12-07 | None |
| [ADR-005](ADR-005-ingredient-shortlist.md) | Phase 1 ingredient shortlist | 8 ingredient groups incl. pre-workout blends | Approved 2026-12-07 | Phase 1 coverage |
| [ADR-006](ADR-006-repository.md) | Repository | Private GitHub repo, public later; WSL2 clone | Approved 2026-12-07 | None |
| [ADR-007](ADR-007-documentation-structure.md) | Documentation structure | CLAUDE.md + docs/ folder | Approved 2026-12-07 | ADR-006 |
| [ADR-008](ADR-008-phase1-sampling.md) | Phase 1 sampling location | Claude's cloud workspace | Approved 2026-12-07 | None |
| [ADR-009](ADR-009-language-validation.md) | French and Japanese validation | Machine-checked, labelled unvalidated, cut if weak | Approved 2026-12-07 | Evaluation framework |
| [ADR-010](ADR-010-history-in-scope.md) | Feature 9 scope after Phase 1 | Proposed: back in core scope, inferred order labelled | Proposed 2026-12-07 | Data Readiness Report |

## Deferred decisions

| Decision | Waits for |
| --- | --- |
| History design (if ADR-010 approved) | Phase 2 |
| Evaluation targets | Phase 1 baselines |
| Local LLM, embedding model, reranker | Phase 3 hardware check |
| Kubernetes distribution; where Ollama runs | Phase 3 |
| UI stack; Terraform vs Helm split; dbt vs plain SQL; orchestration | Phase 2 |
