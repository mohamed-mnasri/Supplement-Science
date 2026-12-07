# ADR-012: Raw snapshots, dbt-modelled core, Alembic-managed app schema

- **Status:** Proposed 2026-12-07 (Phase 2; awaiting Mohamed's approval)
- **Depends on:** ADR-008, Data Readiness Report

## Problem

Source data is messy (units, servings, names) and changes over time; the app also writes its own data (embeddings, claims, verdicts).

## Options considered

- A: Python-only transforms and one migration tool.
- B: dbt for everything including app tables.
- C: Immutable JSONB raw layer; dbt (dbt-postgres) for staging, intermediate and core models plus data tests; Alembic for app and eval schemas.

## Decision (recommended)

**C.** dbt never writes app tables; the app never writes core tables.

## Trade-offs

Two tools touch one database, so the ownership rule must hold; in return each tool does what it is best at: dbt for tested, documented SQL models and lineage, Alembic for application-owned schema migrations.

## How it will be evaluated

dbt test pass rates and freshness on every pipeline run; normalisation and unit conversion accuracy on labelled samples; idempotency test (run ingestion twice, identical marts).

## How to explain it in an interview

"Raw is append-only with content hashes, so I can replay and only process what changed. dbt turns it into tested models with lineage, and the application owns its own schema through migrations, with a strict rule about which tool writes where."
