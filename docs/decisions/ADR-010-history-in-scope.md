# ADR-010: Keep historical formulation tracking in the core scope

- **Status:** Proposed 2026-12-07 (awaiting Mohamed's approval)
- **Supersedes, if approved:** ADR-002 (its fallback condition was not met)
- **Depends on:** Data Readiness Report

## Context

ADR-002 made Feature 9 a stretch goal *if* DSLD had no version lineage. Phase 1 found that NIH links labels of the same product (`labelRelationships`, 76% of sampled labels), every label carries a `productVersionCode`, and 68 of 118 sampled same-product pairs showed a formulation or serving difference before manual checks.

## Options considered

- A: Keep Feature 9 as a stretch goal anyway.
- B: Move Feature 9 back into the core scope, built only on NIH "same product" links, with version order and change dates labelled as inferred and each reported change manually confirmed.

## Decision

Recommended: **B**.

## Consequences

Feature 9 becomes a strong, honest demonstration of temporal modelling, change detection and selective re-processing. It adds a milestone after the core slice. It never claims when a manufacturer changed a formula, only when NIH captured each label.
