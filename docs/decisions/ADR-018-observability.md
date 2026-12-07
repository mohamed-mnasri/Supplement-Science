# ADR-018: Prometheus and Grafana metrics, structured logs; tracing deferred

- **Status:** Proposed 2026-12-07 (Phase 2; awaiting Mohamed's approval)
- **Depends on:** ADR-011

## Problem

The brief requires performance, token, resource and error monitoring on one machine with limited RAM.

## Options considered

- A: Full stack: Prometheus, Grafana, Loki, OpenTelemetry tracing.
- B: Prometheus and Grafana, structured JSON logs to stdout, compute accounting (tokens, inference seconds); Loki and tracing deferred.

## Decision (recommended)

**B.**

## Trade-offs

No log search UI or distributed traces; acceptable because a request touches only three components and stage timings are recorded as metrics.

## How it will be evaluated

Dashboards answer: P50/P95 per endpoint and stage, tokens per verdict, job failures and retries, CPU/RAM per workload during experiments.

## How to explain it in an interview

"I instrumented what I needed to answer specific questions, like whether the embedding backfill hurts API latency, and deferred tools that would cost RAM without answering a new question."
