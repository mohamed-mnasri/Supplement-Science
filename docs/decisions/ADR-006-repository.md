# ADR-006: Repository location and visibility

- **Status:** Approved 2026-12-07 by Mohamed (Phase 0, decision D-06). Clone location superseded by ADR-020 on 2026-12-07.
- **Depends on:** None

## Context

The project needs version control and CI, and will be shown publicly later.

## Options considered

- A: New private GitHub repo, public later; local clone in the WSL2 Linux filesystem.
- B: Public from day one.
- C: Local only.

## Decision

**A.** Repository `Supplement-Science` under Mohamed's GitHub account. Local clone at `~/projects/supplement-science` inside WSL2 (not `/mnt/c`), set up in Phase 4.

## Consequences

Private while rough; made public before the LinkedIn launch. Free private-repository Actions minutes are limited, so heavy CI waits until the repo is public.
