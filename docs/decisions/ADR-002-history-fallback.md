# ADR-002: Historical formulation tracking if DSLD lacks version lineage

- **Status:** Approved 2026-12-07 by Mohamed (Phase 0, decision D-02). Superseded by ADR-010 on 2026-12-07.
- **Depends on:** Phase 1 lineage check

## Context

Feature 9 needs to know that two labels are successive versions of one product. DSLD is not known to link them, and its entry date is when NIH captured a label, not when the formulation changed.

## Options considered

- A: Keep the original design regardless.
- B: Inferred version pairs with confidence scores and manual confirmation, labelled inferred or confirmed.
- C: Demote Feature 9 to a stretch goal.

## Decision

**C.** If Phase 1 confirms there is no reliable lineage, Feature 9 becomes a stretch goal. Phase 1 still checks lineage.

## Consequences

Lower risk and effort. Incremental ingestion and content hashing remain in the core pipeline (label updates still need idempotent re-processing), so the core data-engineering demonstration is kept.
