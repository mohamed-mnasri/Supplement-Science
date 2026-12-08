# ADR-004: Delivery approach

- **Status:** Accepted 2026-12-07
- **Depends on:** None

## Context

Nine features plus Kubernetes, Terraform and multilingual evaluation is a large scope for one developer. Baselines must exist before optimisation.

## Options considered

- A: Feature by feature.
- B: One-ingredient vertical slice end to end, then widen ingredients, then advanced retrieval, then Kubernetes and Terraform.

## Decision

**B**, starting with creatine.

## Consequences

Something demonstrable early; every later technique is measured against a working baseline. Infrastructure is built around a working application.
