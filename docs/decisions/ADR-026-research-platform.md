# ADR-026: Simplify to a research and product intelligence platform

- **Status:** Accepted 2026-12-11. Supersedes ADR-014 (verdict engine) and ADR-009 (language
  validation); replaces the scope of 2026-12-07.

## Context

The verdict engine compiled marketing claims, retrieved supporting and contradicting studies,
classified stances with a 4B local model and combined them with deterministic rules into six
verdict classes. After several rounds of fixes it reached 41/58 on the dev set and 13/20 on the
frozen set. The weak links (stance classification, applicability, dose and formulation
judgements) are judgements that a small model makes unreliably and that are hard to verify.
Multilingual support added risk without a validated benefit.

## Decision

Remove the verdict pipeline, its prompts, endpoints, tests and benchmarks, and the multilingual
features. Keep the data platform (DSLD labels, PMC corpus, dbt, pgvector, hybrid search) and
build six features that only report what sources state: product explorer, product comparison,
research explorer, a selected-paper question assistant with verified quotes, research
comparison and label history. Keep the local model; no cloud models are used.

## Consequences

- Every displayed fact is either a database value from a label or a quote checked word for word
  against a paper.
- Evaluation moves from verdict accuracy to factual question answering (accuracy, retrieval hit
  rate, verbatim citations, grounding, declining unanswerable questions).
- The old engine stays in git history; its datasets and results are in `eval/archive/`, and its
  design docs in `docs/archive/`, marked superseded. Database tables it used are left in place.
