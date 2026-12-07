# ADR-019: Terraform for cluster and platform; Kustomize for the application

- **Status:** Proposed 2026-12-07 (Phase 2; awaiting Mohamed's approval)
- **Depends on:** ADR-013, Phase 3 distribution

## Problem

Terraform and Kubernetes manifests can both create cluster objects; overlapping ownership causes drift fights.

## Options considered

- A: Terraform for everything, including app Deployments.
- B: Manifests only, cluster created by hand.
- C: Terraform owns the cluster and platform layer (namespaces, quotas, limit ranges, network policies, priority classes, secrets bootstrap, monitoring Helm release); Kustomize owns application workloads.

## Decision (recommended)

**C.** Local state, separate dev and demo workspaces; drift checked with terraform plan -detailed-exitcode.

## Trade-offs

Two tools to learn; clear ownership avoids conflicts. Local state is not shared, which is fine for one developer and documented as such.

## How it will be evaluated

Reproducibility: destroy and recreate the environment from scratch and time it; drift demo (edit a quota by hand, plan detects it).

## How to explain it in an interview

"Terraform owns the long-lived foundation, where drift matters; application releases are frequent and declarative, so they live in Kustomize. Each object has exactly one owner."
