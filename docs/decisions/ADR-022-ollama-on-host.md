# ADR-022: Ollama on the Windows host; 3-4B model; thermal limits

- **Status:** Proposed 2026-12-07 (Phase 3; awaiting Mohamed's approval)
- **Depends on:** ADR-017, ADR-021, Environment Readiness Report

## Problem

The RTX 2060 laptop GPU has 6 GB of VRAM (about 4 GB free), the laptop runs hot, and GPU access from a kind cluster inside Docker Desktop is fragile.

## Options considered

- A: Ollama Windows app on the host, reached from containers at host.docker.internal:11434.
- B: Ollama in the cluster with GPU passthrough.
- C: CPU-only inference in the cluster.

## Decision (recommended)

**A.** A 3-4B instruction model at 4-bit plus BGE-M3; one request at a time; at most two loaded models; GPU-layer limits for sustained jobs so the CPU shares the load; GPU temperature logged during benchmarks with a pause threshold.

## Trade-offs

The model server sits outside Kubernetes, so the cluster does not schedule or restart it; the app treats it as an external dependency with health checks, retries and timeouts, and the docs state this. GPU inference stays fast and proven on this machine.

## How it will be evaluated

Tokens per second, P95 latency and peak GPU temperature at full GPU versus split CPU/GPU; JSON validity and multilingual quality across 2-3 candidate models.

## How to explain it in an interview

"The GPU is a laptop part with 6 GB, so I ran the model server natively where it has direct GPU access, treated it as an external dependency from the cluster, and measured the speed-versus-temperature trade-off of splitting layers between CPU and GPU."
