# ADR-013: Kubernetes CronJobs and Jobs over a work-queue table; Compose for development

- **Status:** Proposed 2026-12-07 (Phase 2; awaiting Mohamed's approval)
- **Depends on:** ADR-011

## Problem

Ingestion, transformation and enrichment must run on a schedule, survive crashes and never run twice at once.

## Options considered

- A: Apache Airflow.
- B: Kubernetes CronJobs and Jobs, with job state and work items in Postgres (SKIP LOCKED leases).
- C: Cron on the host.

## Decision (recommended)

**B.** Docker Compose remains the inner development loop; Kubernetes is the deployment target.

## Trade-offs

No DAG UI or cross-job dependency management; a short chain (ingest, then dbt, then enrich) is triggered in sequence. Airflow can be added if dependencies grow. Saves the memory of a scheduler stack on one machine, and Mohamed already demonstrates Airflow elsewhere.

## How it will be evaluated

Crash-recovery experiment: kill pods mid-run, verify no duplicates and no lost items; CronJob overlap test.

## How to explain it in an interview

"I used the platform's own scheduling and made every job idempotent with leases on a work-queue table, so a crashed pod just gets rescheduled and picks up where it left off."
