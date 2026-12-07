# ADR-003: Licence policy for scientific full text

- **Status:** Approved 2026-12-07 by Mohamed (Phase 0, decision D-03)
- **Depends on:** None

## Context

Only part of PubMed Central is licensed for reuse. Chunking, translating and quoting articles is easiest to defend for permissive licences. Since August 2026 the PMC Cloud Service on AWS is the primary distribution channel (no account needed).

## Options considered

- A: The whole commercial-use subset (CC BY, CC0, CC BY-SA, CC BY-ND).
- B: Also index the non-commercial subset locally.
- C: Full text only for CC BY and CC0; metadata only (IDs, title, publication type) for other articles.

## Decision

**C.**

## Consequences

Smaller corpus with clean terms. Metadata for non-ingested articles lets us measure the open-access coverage gap. CC BY attribution is kept through citation metadata, without storing unnecessary personal data. Corpus text is never committed to the repository.
