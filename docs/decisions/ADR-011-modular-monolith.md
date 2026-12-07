# ADR-011: Modular monolith: one codebase, one image, several deployables

- **Status:** Proposed 2026-12-07 (Phase 2; awaiting Mohamed's approval)
- **Depends on:** ADR-004

## Problem

The system has an API and several batch workloads (ingestion, transformation, enrichment, evaluation) with very different resource needs, maintained by one developer.

## Options considered

- A: Microservices per subsystem with network APIs.
- B: Single process doing everything.
- C: One Python package and image, run as separate Kubernetes workloads (API Deployment, CronJobs, Jobs).

## Decision (recommended)

**C.**

## Trade-offs

Gets workload isolation and independent scaling without inter-service APIs, versioning or distributed debugging. The cost is that a shared code change redeploys every workload, which is acceptable for one team.

## How it will be evaluated

Reliability experiments in architecture section 6.2 (pod kill, backfill under load, rolling update).

## How to explain it in an interview

"I split by workload, not by domain. The embedding backfill and the API have different resource profiles, so they run as separate pods with their own limits, but they share one codebase and one data model, so I avoided the overhead of microservices."
