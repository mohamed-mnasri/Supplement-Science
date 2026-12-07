# ADR-007: Documentation structure

- **Status:** Approved 2026-12-07 by Mohamed (Phase 0, decision D-07)
- **Depends on:** ADR-006

## Context

Docs are the source of truth across sessions. The brief suggested nine top-level files.

## Options considered

- A: Nine top-level files (CLAUDE.md, PROJECT_SCOPE.md, DECISIONS.md, ...).
- B: Short CLAUDE.md plus a docs/ folder, one ADR per decision.

## Decision

**B.** `CLAUDE.md`, `docs/status.md`, `docs/scope.md`, `docs/decisions/` (index plus ADRs), `docs/tooling.md`, then `docs/data/readiness.md` and `docs/data/sources.md` (Phase 1), `docs/architecture.md` (Phase 2), `docs/environment.md` (Phases 3-4), `docs/plan.md` (Phase 5), `docs/evaluation.md` (Phase 5 on). Each is created when its phase starts.

## Consequences

No speculative docs; no duplication. A change to an approved decision is a new ADR that supersedes the old one.
