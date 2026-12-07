# Environment

Phase 3 (environment inspection), started 2026-12-07. Status: **in progress**. This file becomes the Environment Readiness Report once the read-only checks have run; Phase 4 adds the setup and validation results.

## 1. Detected so far (Windows DxDiag report, supplied by Mohamed 2026-12-07)

| Item | Value | Notes |
| --- | --- | --- |
| Machine | MSI GF65 Thin 10SER laptop | Thin chassis: thermals are a real constraint |
| OS | Windows 11 Pro 64-bit, build 26200 | Recent enough for WSL2 GPU support |
| CPU | Intel Core i7-10750H, 6 cores / 12 threads, 2.6 GHz base | |
| RAM | 32 GB (32,588 MB usable) | Page file showed 27 GB in use at capture time, so other apps were already pressing on memory |
| GPU | NVIDIA GeForce RTX 2060 (laptop) + Intel UHD Graphics (hybrid) | VRAM not in the report; laptop RTX 2060 is normally 6 GB, to confirm with `nvidia-smi` |
| NVIDIA driver files | Dated December 2024 | Version to confirm |
| Disk C: | 214.5 GB free of 465.3 GB (Kingston NVMe) | WSL2 distro lives here by default |
| Disk D: | 397.2 GB free of 953.9 GB (WD NVMe) | Option for large model and dataset files |

Mohamed's own benchmark: an Ollama 4B model ran without issues. Requirement: split work between CPU and GPU so that neither overheats.

## 2. Still to inspect (read-only)

WSL2 version and distro, WSL memory/CPU limits, GPU visibility and VRAM inside WSL, Docker engine and its resources, Python, Git, Ollama and installed models, Kubernetes tools, Terraform, existing PostgreSQL containers, port conflicts, existing project folders.

Scripts (both change nothing and write one text report):

| Script | Run in | What it reads |
| --- | --- | --- |
| [`scripts/inspect/inspect-windows.ps1`](../scripts/inspect/inspect-windows.ps1) | Windows PowerShell, normal user | OS, CPU, RAM, page file, GPUs and `nvidia-smi`, disks, `wsl --version`, `wsl -l -v`, `.wslconfig`, tools on PATH and their versions, Docker summary, Ollama models, listening ports 80/443/3000/5432/6443/8000/8080/9090/11434 |
| [`scripts/inspect/inspect-wsl.sh`](../scripts/inspect/inspect-wsl.sh) | WSL2 Bash, normal user, no sudo | Distro, kernel, systemd, cores, memory, `nvidia-smi`, disk, Docker info, containers and volumes, Python/uv/Git, psql, Ollama, dbt, kubectl/kind/k3d/minikube/Helm/Terraform, kube contexts, `~/projects`, Python venvs, listening ports |

## 3. Provisional sizing (to confirm after the checks)

| Component | Provisional choice | Reason |
| --- | --- | --- |
| Main LLM | 3-4B instruction model, 4-bit quantised (about 2.5-3.5 GB) | Proven on this laptop; fits 6 GB VRAM with room for embeddings. 7-8B models only as a measured CPU+GPU split experiment |
| Embeddings | BGE-M3 (about 1.1 GB at fp16) | Fits beside the LLM in 6 GB VRAM |
| Reranker | Optional; only if VRAM and latency allow | ADR-017 |
| Thermal and load policy | One LLM request at a time; a capped number of GPU layers so part of the model runs on CPU when sustained jobs run; batch jobs with pauses; GPU temperature logged during every benchmark | Mohamed's no-overheating requirement; measured, not assumed |
| WSL2 memory | About 16-20 GB for WSL (rest for Windows) | 32 GB total and existing memory pressure; any `.wslconfig` change needs approval in Phase 4 |
| Storage | Repo and Docker data inside WSL (C:); large model files possibly on D: | C: has about 214 GB free |
