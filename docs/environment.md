# Environment

Phase 3 Environment Readiness Report, 2026-12-07. Status: **awaiting Mohamed's approval** (gate to Phase 4: installation). Phase 4 adds setup steps and validation results to this file.

**Summary: ready with limitations.** The laptop can run the whole design: a 4B model and the embedding model fit in the RTX 2060's 6 GB of video memory, and 32 GB of RAM is enough for a small local cluster if memory is capped. The environment is **Windows only**: there is no Linux distribution installed, only Docker Desktop's internal `docker-desktop` WSL distro. Every command in this project therefore runs in **Windows PowerShell**, and everything Linux-based runs inside Docker containers. Missing tools: Terraform, kind, and a project Python version. The main risks are memory pressure from other apps and laptop thermals.

Sources: DxDiag report and `scripts/inspect/inspect-windows.ps1` output, both supplied by Mohamed on 2026-12-07. Nothing below is assumed unless marked "to verify".

## 1. Detected hardware

| Item | Value | Implication |
| --- | --- | --- |
| Machine | MSI GF65 Thin 10SER laptop | Thin chassis: sustained GPU/CPU load must be limited |
| CPU | Intel Core i7-10750H, 6 cores / 12 threads, 2.6 GHz base | Enough for Postgres, API and jobs; CPU inference is slow |
| RAM | 32 GB; **13.1 GB free and 5 GB page file free** at inspection | Other apps already use a lot of memory; the Docker VM must be capped |
| GPU | NVIDIA GeForce RTX 2060 laptop, **6,144 MiB VRAM** (1,806 MiB in use at idle), 49 °C idle | About 4 GB VRAM realistically free for models |
| GPU driver | NVIDIA 566.36 | Supports CUDA for Ollama on Windows |
| Integrated GPU | Intel UHD Graphics (driver from 2020) | Not used |
| Disk C: | 168 GB free of 455 GB | Docker Desktop data lives here by default |
| Disk D: | 311 GB free of 931 GB | Good place for the repository and model files |

## 2. Installed software

| Tool | Found | Version | Notes |
| --- | --- | --- | --- |
| Windows 11 Pro | Yes | Build 26200 | Hypervisor present |
| WSL | Yes | 3.0.5, kernel 6.18.58 | Only used internally by Docker Desktop; **no user distro** |
| `.wslconfig` | No | WSL defaults | Docker VM may take up to 50% of RAM (16 GB) |
| Docker Desktop | Yes | Docker 29.9.3 | Engine was not running during inspection; free for personal use ([licence](https://docs.docker.com/subscription/desktop-license/)) |
| kubectl | Yes | Bundled with Docker Desktop | Version not captured (script bug, fixed) |
| Git | Yes | 2.56.1 | |
| Python | Yes | 3.14.3 (Python install manager) | System Python left untouched; project pins its own version |
| uv | Yes | Version not printed | To verify (`uv --version`) |
| Ollama | Yes | 0.40.17, Windows app | Not running during inspection; installed models unknown |
| VS Code | Yes | 1.148.0 | |
| Terraform | **No** | | Needed |
| kind / k3d / minikube | **No** | | One needed (decision below) |
| Helm CLI | No | | Not needed: Terraform's Helm provider installs charts without the CLI |
| PostgreSQL | Not on Windows | | Runs in containers only |

Not captured: listening ports (the script stopped after the Ollama check). Phase 4 re-checks ports 5432, 8000, 3000, 9090 and 11434 before anything starts.

## 3. Where each component runs

```mermaid
flowchart TB
  subgraph WIN[Windows 11, PowerShell]
    GIT[Git + repo on D:]
    UV[uv: project Python + dbt, tests]
    TF[Terraform]
    KC[kubectl]
    OLL[Ollama app: LLM + embeddings on RTX 2060]
  end
  subgraph DD[Docker Desktop VM, memory capped]
    COMPOSE[Compose dev stack: postgres + pgvector, api]
    subgraph KIND[kind cluster created by Terraform]
      APP[api, jobs, postgres]
      OBS[prometheus, grafana]
    end
  end
  TF --> KIND
  KC --> KIND
  APP -->|host.docker.internal:11434| OLL
  COMPOSE -->|host.docker.internal:11434| OLL
```

| Component | Runs in | Why |
| --- | --- | --- |
| Repository | Windows, `D:\projects\supplement-science` | No Linux distro; D: has space |
| Python tooling (app dev, tests, dbt CLI) | Windows, project virtual environment made by uv, Python 3.13 | dbt supports Python 3.11-3.14 ([dbt docs](https://docs.getdbt.com/faqs/Core/install-python-compatibility)); 3.13 is the safer pick for ML libraries; system 3.14 stays untouched |
| PostgreSQL + pgvector | Container (Compose for dev, StatefulSet in kind) | Official `pgvector/pgvector` image; nothing installed on Windows |
| API and jobs | Containers | Same image in Compose and Kubernetes |
| Kubernetes | kind, inside Docker Desktop, created by Terraform | ADR-021 |
| LLM and embeddings | Ollama app on Windows, using the GPU directly | ADR-022; GPU inside a local cluster on Docker Desktop is fragile |
| Terraform, kubectl | Windows | Native Windows binaries |

## 4. Resource budget

| Workload | RAM | VRAM |
| --- | --- | --- |
| Windows + other apps | about 14-16 GB (observed pressure) | about 1.8 GB (desktop) |
| Docker Desktop VM cap | **10-12 GB** (proposed `.wslconfig`, needs approval) | |
| inside it: kind node, Postgres, api, jobs | about 5-7 GB | |
| inside it: Prometheus + Grafana | about 1 GB | |
| Ollama: 4B model, 4-bit (about 3 GB) + BGE-M3 (about 1.2 GB) | about 1-2 GB RAM | about 4 GB at full offload |

The 4B model and BGE-M3 together nearly fill the free VRAM, so the default is to keep only one large model loaded at a time during batch jobs, and to offload part of the LLM to the CPU when both are needed.

## 5. Model sizing and thermal policy

| Item | Recommendation |
| --- | --- |
| Main LLM | A 3-4B instruction model, 4-bit (Mohamed's proven size). Candidates compared in Phase 4 on Arabic, French and Japanese output and JSON reliability. 7-8B only as a measured experiment |
| Embeddings | BGE-M3 through Ollama, if its vectors match the reference model on a sample (ADR-017) |
| Concurrency | `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=2` ([Ollama FAQ](https://docs.ollama.com/faq)) |
| CPU/GPU split | Per-request GPU-layer limit (`num_gpu` option, to verify in Phase 4) so sustained jobs run part of the model on CPU; `ollama ps` shows the CPU/GPU split |
| Batch jobs | Small batches with pauses; job concurrency capped at 1 for LLM work |
| Monitoring | GPU temperature, utilisation and memory logged every 5 s during benchmarks (`nvidia-smi --query-gpu=temperature.gpu,utilization.gpu,memory.used --format=csv -l 5`); CPU load from Prometheus |
| Stop rule | Pause a batch if the GPU passes a temperature threshold agreed in Phase 4 (starting point 80 °C) |

## 6. Compatibility concerns

1. **No Linux distro.** ADR-006 assumed a WSL2 Ubuntu clone; that does not exist. ADR-020 (proposed) moves development to Windows + Docker Desktop.
2. **Windows paths in containers.** Bind mounts from Windows into Docker Desktop are slower; Compose mounts only source code, and data lives in Docker volumes.
3. **Line endings.** Git on Windows can convert scripts to CRLF and break them in Linux containers; a `.gitattributes` file forces LF for `*.sh`, `*.sql`, `*.py`, `*.yaml`.
4. **Containers reaching Ollama.** Ollama listens on 127.0.0.1 by default. Phase 4 tests `host.docker.internal:11434` from a container; if it fails, Ollama's bind address changes, with the Windows firewall limiting access to local networks only.
5. **Terraform licence.** Terraform 1.6+ is under the Business Source License, which allows running it on your own infrastructure for free ([summary](https://spacelift.io/blog/hashicorps-license-change)). OpenTofu (MPL-2.0) is a drop-in alternative if a fully open-source licence is preferred.

## 7. Storage

| Item | Size | Location |
| --- | --- | --- |
| Docker images and volumes | about 15-25 GB | C: (Docker Desktop default) |
| Ollama models (LLM + BGE-M3, plus one alternative) | about 6-10 GB | Default location, or D: via `OLLAMA_MODELS` if C: gets tight |
| Data samples and corpus | about 2-5 GB | Docker volume |
| Repository | under 100 MB | D: |

## 8. Phase 4 setup plan (each step needs approval before it runs)

| # | Step | Command run in |
| --- | --- | --- |
| 1 | Start Docker Desktop; confirm the engine and its memory | PowerShell |
| 2 | Cap the Docker VM memory with `%USERPROFILE%\.wslconfig` (10-12 GB) | PowerShell / Notepad |
| 3 | Clone the repo to `D:\projects\supplement-science`; add `.gitattributes` | PowerShell |
| 4 | Install Python 3.13 for the project with uv (no change to system Python) | PowerShell |
| 5 | Install Terraform and kind (official Windows binaries or winget) | PowerShell |
| 6 | Start Ollama; set `OLLAMA_NUM_PARALLEL` and `OLLAMA_MAX_LOADED_MODELS`; pull the LLM and BGE-M3 | PowerShell |
| 7 | Smoke tests: pgvector container, container-to-Ollama call, kind cluster from Terraform, GPU temperature log during a short generation run | PowerShell |

Each step will come with purpose, exact command, expected output, verification, common errors and how to undo it.

## 9. Setup blockers

None. Three decisions are proposed: ADR-020 to ADR-022.
