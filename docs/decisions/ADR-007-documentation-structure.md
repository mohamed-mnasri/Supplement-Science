# ADR-007: Documentation structure

- **Status:** Accepted 2026-12-07
- **Depends on:** ADR-006

## Context

Docs are the source of truth across sessions. The brief suggested nine top-level files.

## Options considered

- A: Nine top-level files (PROJECT_SCOPE.md, DECISIONS.md, ...).
- B: A short README plus a docs/ folder, one ADR per decision.

## Decision

**B.** `README.md`, `docs/scope.md`, `docs/decisions/` (index plus ADRs), then `docs/data/readiness.md` and `docs/data/sources.md` (Phase 1), `docs/architecture.md` (Phase 2), `docs/evaluation.md` (Phase 5 on). Each is created when its phase starts.

## Consequences

No speculative docs; no duplication. A change to an approved decision is a new ADR that supersedes the old one.
