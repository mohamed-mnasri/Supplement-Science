# ADR-021: Local Kubernetes with kind on Docker Desktop, created by Terraform

- **Status:** Proposed 2026-12-07 (Phase 3; awaiting Mohamed's approval)
- **Depends on:** ADR-019, ADR-020

## Problem

Kubernetes must be local, free, reproducible and created by Terraform (ADR-019).

## Options considered

- A: kind (Apache-2.0) created by Terraform's kind provider, running as containers in Docker Desktop.
- B: Docker Desktop's built-in Kubernetes (switched on in the GUI).
- C: minikube or k3d.

## Decision (recommended)

**A.**

## Trade-offs

kind clusters are disposable and fully declared in code, which is what makes Terraform's create, destroy and drift story real; the built-in Docker Desktop cluster is enabled by a GUI toggle, which Terraform cannot own. kind has no GPU support, which is why Ollama stays on the host (ADR-022). A community Terraform provider is less mature than official ones; the version is pinned.

## How it will be evaluated

Time to create and destroy the cluster from scratch; reliability experiments in architecture section 6.2.

## How to explain it in an interview

"I picked kind because the whole cluster is code: Terraform can create it, destroy it and detect drift. A GUI-enabled cluster can't be reproduced the same way."
