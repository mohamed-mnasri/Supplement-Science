# ADR-020: Develop on Windows with Docker Desktop; no Linux distro

- **Status:** Proposed 2026-12-07 (Phase 3; awaiting Mohamed's approval)
- **Depends on:** Environment Readiness Report; supersedes the clone location in ADR-006

## Problem

ADR-006 placed the local clone in a WSL2 Ubuntu filesystem, but the laptop has no user Linux distro, only Docker Desktop's internal one, and Mohamed works in Windows.

## Options considered

- A: Windows only: repo on D:, tooling in PowerShell (uv, Terraform, kubectl), everything Linux in Docker containers.
- B: Install an Ubuntu WSL distro and develop inside it.

## Decision (recommended)

**A.** Repository at `D:\projects\supplement-science`; `.gitattributes` forces LF line endings for scripts and code; Compose bind-mounts only source code. ADR-006's other parts (private GitHub repo, public later) stand.

## Trade-offs

Bind mounts from Windows are slower than a Linux filesystem, and a few tools behave differently on Windows; in exchange there is no second OS to maintain and the setup matches how Mohamed works. Containers keep the runtime identical to the cluster.

## How it will be evaluated

Phase 4 smoke tests; Compose stack start time and test-suite time on Windows.

## How to explain it in an interview

"I developed on Windows and pushed everything Linux-specific into containers, so the same image runs in Compose and in Kubernetes, and the host OS barely matters."
