# ADR-008: Where Phase 1 data sampling runs

- **Status:** Approved 2026-12-07 by Mohamed (Phase 0, decision D-08)
- **Depends on:** None

## Context

Phase 1 must inspect real records before architecture. Mohamed's environment is not inspected until Phase 3.

## Options considered

- A: Throwaway scripts in Claude's cloud workspace (about 200 DSLD labels, up to 150 articles, under 500 MB); results saved to the project files.
- B: Run on Mohamed's PC.

## Decision

**A.**

## Consequences

No change to Mohamed's machine before Phase 3. Exploration scripts are not production code and are not committed to the application.
