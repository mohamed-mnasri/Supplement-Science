# ADR-009: Validation of French and Japanese

- **Status:** Approved 2026-12-07 by Mohamed (Phase 0, decision D-09)
- **Depends on:** Evaluation framework (Phase 5)

## Context

Mohamed can judge English and Arabic. Nobody is available to review French or Japanese, and AI labels must not be treated as ground truth.

## Options considered

- A: Keep French and Japanese, machine-checked, labelled unvalidated, cut if checks fail.
- B: Reduce to English and Arabic now.
- C: Treat model review as validation.

## Decision

**A.** English and Arabic are human-reviewed. French and Japanese are checked with back-translation, numeric consistency checks and a second local model.

## Consequences

Cross-lingual depth is kept with honest labelling. French and Japanese are removed if they fail checks on the frozen evaluation set; that removal would be recorded as a new ADR.
