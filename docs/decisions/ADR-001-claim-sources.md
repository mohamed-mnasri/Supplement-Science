# ADR-001: Sources of assessable marketing claims

- **Status:** Approved 2026-12-07 by Mohamed (Phase 0, decision D-01)
- **Depends on:** Phase 1 claim-quality count

## Context

DSLD label statements are expected to be short, FDA-style structure/function claims ("supports muscle recovery"), rarely holding effect size, comparator or duration. Brand websites and retailer pages hold bolder claims but cannot be scraped within their terms.

## Options considered

- A: DSLD label statements only.
- B: DSLD statements, plus claims users paste at run time, plus a curated claim set written by people from real-world marketing patterns.
- C: B plus AI-generated claims.

## Decision

**B.** AI-generated claims may be used during development only, never in evaluation, and are always labelled synthetic.

## Consequences

Feature 1 gets realistic, testable inputs without scraping. Each claim records its origin (dsld, user, curated, synthetic). Phase 1 measures how many DSLD statements are assessable.
