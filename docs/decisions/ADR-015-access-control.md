# ADR-015: Workspace isolation with PostgreSQL row-level security

- **Status:** Proposed 2026-12-07 (Phase 2; awaiting Mohamed's approval)
- **Depends on:** None

## Problem

The brief requires meaningful access control and leakage prevention without an enterprise identity platform.

## Options considered

- A: Filtering in application code only.
- B: Separate databases per workspace.
- C: Row-level security on chunks, documents and derived rows; API keys mapped to one workspace; public corpus has workspace_id NULL.

## Decision (recommended)

**C.**

## Trade-offs

RLS adds a per-transaction setting and needs care with connection pooling (the setting is applied with SET LOCAL inside each transaction). Limited scope: no SSO or roles beyond workspace member.

## How it will be evaluated

Canary leakage tests through search, verdicts and explanations (target zero leaks); a test that the app role cannot bypass RLS.

## How to explain it in an interview

"Even if a query in my code forgets a filter, the database itself refuses to return another workspace's rows, and I prove it with planted canary documents."
