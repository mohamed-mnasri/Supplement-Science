# ADR-027: Minimal local Kubernetes deployment with Terraform

- **Status:** Accepted 2026-12-11. Narrows ADR-019 and ADR-021.

## Decision

Containerise only the FastAPI app. Run it on a single-node kind cluster; create the namespace,
ConfigMap, Secret, Deployment (one replica, probes, resource limits) and Service with
Terraform's Kubernetes provider. Load the image with `kind load` (no registry). PostgreSQL stays
in Docker Compose and Ollama on the Windows host; the pod reaches both through
`host.docker.internal`, checked from inside the cluster. Terraform does not create the cluster
(one `kind create cluster` command), and there is no Helm, ingress, autoscaling or Kustomize.

## Consequences

- Shows a real image, cluster and Terraform-managed resources at no cost and little RAM.
- The database password sits in local Terraform state and a Kubernetes Secret.
- The GPU temperature guard does not run inside the pod (no `nvidia-smi`); batch jobs stay on
  the host where it runs.
