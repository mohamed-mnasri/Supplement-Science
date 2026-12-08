# ADR-008: Where Phase 1 data sampling runs

- **Status:** Accepted 2026-12-07
- **Depends on:** None

## Context

Phase 1 must inspect real records before architecture. The development laptop is not inspected until Phase 3.

## Options considered

- A: Throwaway scripts in a disposable cloud workspace (about 200 DSLD labels, up to 150 articles, under 500 MB); results saved to the project files.
- B: Run on the development laptop.

## Decision

**A.**

## Consequences

No change to the development laptop before Phase 3. Exploration scripts are not production code and are not committed to the application.
