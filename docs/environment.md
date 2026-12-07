# Environment

Phase 3 Environment Readiness Report, 2026-12-07. Status: **approved by Mohamed 2026-12-07** (PR #3; Docker VM capped at 10 GB). Section 10 is the Phase 4 setup guide; section 11 holds the validation results (2026-12-07: environment ready).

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
| Docker Desktop VM cap | **10 GB** (approved) | |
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

1. **No Linux distro.** ADR-006 assumed a WSL2 Ubuntu clone; that does not exist. ADR-020 moves development to Windows + Docker Desktop.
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
| 2 | Cap the Docker VM memory with `%USERPROFILE%\.wslconfig` (10 GB, approved) | PowerShell / Notepad |
| 3 | Clone the repo to `D:\projects\supplement-science`; add `.gitattributes` | PowerShell |
| 4 | Install Python 3.13 for the project with uv (no change to system Python) | PowerShell |
| 5 | Install Terraform and kind (official Windows binaries or winget) | PowerShell |
| 6 | Start Ollama; set `OLLAMA_NUM_PARALLEL` and `OLLAMA_MAX_LOADED_MODELS`; pull the LLM and BGE-M3 | PowerShell |
| 7 | Smoke tests: pgvector container, container-to-Ollama call, kind cluster from Terraform, GPU temperature log during a short generation run | PowerShell |

Each step will come with purpose, exact command, expected output, verification, common errors and how to undo it.

## 9. Setup blockers

None. ADR-020 to ADR-022 approved 2026-12-07.

## 10. Phase 4 setup guide (Windows PowerShell only)

Approved by Mohamed 2026-12-07. Run every command in **Windows PowerShell** (normal user unless a step says otherwise). Open it with: Windows key, type `PowerShell`, Enter. Paste one block at a time.

### Step 1. Cap Docker Desktop's memory at 10 GB

- **Purpose:** Docker Desktop runs Linux containers inside a small WSL2 virtual machine. Without a cap it may take up to 16 GB, and Windows already uses most of the rest.
- **Command:**
  ```powershell
  "[wsl2]`nmemory=10GB" | Set-Content -Encoding ascii "$env:USERPROFILE\.wslconfig"
  wsl --shutdown
  ```
  `Set-Content` writes the file `C:\Users\<you>\.wslconfig`; `` `n `` is a new line. `wsl --shutdown` stops the VM so the new limit applies at the next start (Docker Desktop stops too).
- **Then:** start Docker Desktop from the Start menu and wait until it says "Engine running".
- **Verify:** `docker info --format '{{.MemTotal}}'` prints about 10,000,000,000 (bytes).
- **Common errors:** `docker: failed to connect to the docker API` means Docker Desktop is still starting; wait and retry.
- **Undo:** `Remove-Item "$env:USERPROFILE\.wslconfig"; wsl --shutdown`, then restart Docker Desktop.

### Step 2. Install Terraform and kind

- **Purpose:** Terraform creates the local Kubernetes cluster and platform (ADR-019); kind runs Kubernetes inside Docker (ADR-021).
- **Command:**
  ```powershell
  winget install --id Hashicorp.Terraform -e
  winget install --id Kubernetes.kind -e
  ```
  `--id ... -e` installs that exact package. winget is Windows' built-in package manager. Accept the source agreement if asked.
- **Then:** close PowerShell and open a new one, so the new PATH is loaded.
- **Verify:** `terraform -version` (expect 1.17.x or newer) and `kind version` (expect 0.33.x or newer).
- **Common errors:** `not recognized as the name of a cmdlet` means the window is still the old one: open a new PowerShell.
- **Undo:** `winget uninstall --id Hashicorp.Terraform -e` and `winget uninstall --id Kubernetes.kind -e`.
- **Licences:** kind is Apache-2.0. Terraform 1.6+ is Business Source License 1.1, free for running on your own infrastructure.

### Step 3. Project Python with uv

- **Purpose:** the project pins Python 3.13 (ADR-020) without touching your system Python 3.14.
- **Command:**
  ```powershell
  uv --version
  uv python install 3.13
  ```
  uv downloads its own Python into its own folder; nothing on PATH changes.
- **Verify:** `uv python find 3.13` prints a path.
- **Undo:** `uv python uninstall 3.13`.

### Step 4. Clone the repository to D:

- **Purpose:** working copy of the project (ADR-020).
- **Command:**
  ```powershell
  New-Item -ItemType Directory -Force D:\projects | Out-Null
  git config --global core.autocrlf input
  git clone https://github.com/mohamed-mnasri/Supplement-Science.git D:\projects\supplement-science
  cd D:\projects\supplement-science
  ```
  `core.autocrlf input` stops Git from converting files to Windows line endings, which would break scripts inside Linux containers. The first clone opens a browser to sign in to GitHub (Git Credential Manager).
- **Verify:** `git log --oneline -3` shows the Phase 3 commit.
- **Undo:** delete the folder; `git config --global --unset core.autocrlf`.

### Step 5. Ollama settings and models

- **Purpose:** one request at a time and at most two models in memory, to protect VRAM and temperature (ADR-022); download the main model and the embedding model.
- **Command:** first quit Ollama from the system tray (right-click the llama icon, Quit). Then:
  ```powershell
  [Environment]::SetEnvironmentVariable('OLLAMA_NUM_PARALLEL', '1', 'User')
  [Environment]::SetEnvironmentVariable('OLLAMA_MAX_LOADED_MODELS', '2', 'User')
  ```
  These set user environment variables, the same as editing them in Settings. Start Ollama again from the Start menu, open a **new** PowerShell, then:
  ```powershell
  ollama pull qwen3.5:4b
  ollama pull bge-m3
  ```
  About 3.5-4 GB and 1.2 GB. `qwen3.5:4b` (Apache-2.0) is the first candidate; other candidates (for example `phi4-mini`, MIT) are pulled during the benchmark milestone.
- **Verify:** `ollama list` shows both models.
- **Common errors:** `pull model manifest: file does not exist` means the tag changed or Ollama is too old: update Ollama from its tray menu, or check the tag on ollama.com/library.
- **Undo:** `ollama rm qwen3.5:4b`, `ollama rm bge-m3`; remove the two variables in Settings > System > About > Advanced system settings > Environment Variables.

### Step 6. GPU temperature check during a short run

- **Purpose:** baseline for the thermal policy.
- **Command:** in one PowerShell window:
  ```powershell
  nvidia-smi --query-gpu=timestamp,temperature.gpu,utilization.gpu,memory.used --format=csv -l 5
  ```
  In a second window:
  ```powershell
  ollama run qwen3.5:4b "Summarise in three sentences what creatine monohydrate is used for in sport."
  ollama ps
  ```
  `ollama ps` shows how the model is split between CPU and GPU (the Processor column). Stop the first window with Ctrl+C after the answer.
- **Record:** the peak temperature and the `ollama ps` line.

### Step 7. Run the verification script

- **Command:**
  ```powershell
  cd D:\projects\supplement-science
  git switch phase4-setup
  powershell -ExecutionPolicy Bypass -File .\scripts\setup\verify-environment.ps1
  ```
  `git switch phase4-setup` moves to the branch that holds this script until it is merged. It checks versions, Docker memory, Ollama models and embedding size, pgvector in a temporary container (deleted afterwards), whether containers can reach Ollama, free ports and GPU state. It writes `supsci-verify.txt` to your Desktop.
- **Then:** upload `supsci-verify.txt` and the Step 6 temperature notes. Those results become section 11 (Environment Validation Report).

### Step 8. kind smoke test (optional, about 2 minutes)

```powershell
kind create cluster --name supsci-smoke
kubectl get nodes
kind delete cluster --name supsci-smoke
```
Expect one node with status `Ready`. The real cluster is created by Terraform during implementation.

## 11. Environment Validation Report

Run on Mohamed's laptop on 2026-12-07 (evening, local time) by Claude, working directly on the machine in Windows PowerShell. Source: `supsci-verify.txt` from `scripts/setup/verify-environment.ps1` (commit `923be0a`) and a Step 6 GPU log. **Result: environment ready.** Every check passed; three points need attention (sections 11.3 and 11.4).

### 11.1 What changed on the machine

| Change | How | Undo |
| --- | --- | --- |
| Repository cloned to `C:\Users\Mohamed\Desktop\PROJECTS\portfolio\Supplement_Science` (not `D:\projects\supplement-science`, see 11.4) | `git clone`; repo-local `core.autocrlf input` (global Git config untouched) | Delete the folder |
| Terraform 1.17.2, kind 0.33.0, uv | `winget install --scope user` (no admin) | `winget uninstall --id <id> -e` |
| Python 3.13.18 for the project | `uv python install 3.13` | `uv python uninstall 3.13` |
| `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=2` | User environment variables; Ollama restarted | Remove the two variables in Settings |
| `bge-m3` pulled (`qwen3.5:4b` was already present) | `ollama pull bge-m3` | `ollama rm bge-m3` |
| Empty 0-byte file `C:\Windows\System32\uv` deleted (it shadowed the real `uv` on PATH) | Elevated `Remove-Item`, approved by Mohamed | Not needed |
| Images `pgvector/pgvector:pg17` and `curlimages/curl:latest` pulled | By the verification script | `docker rmi <image>` |

`.wslconfig` already held `memory=10GB`, so it was left as is. Existing Docker containers belong to another project and were not touched; the script's temporary `supsci-pgtest` container was removed at the end.

### 11.2 Verification results

| Check | Result | Status |
| --- | --- | --- |
| Git | 2.56.1 | Pass |
| uv / Python 3.13 | uv found on PATH; Python 3.13.18 at `%APPDATA%\uv\python\cpython-3.13-windows-x86_64-none` | Pass |
| Terraform | 1.17.2 (1.17.3 available) | Pass |
| kind | 0.33.0 | Pass |
| kubectl | Client 1.36.1 (Docker Desktop) | Pass |
| Docker | Client and server 29.9.3 | Pass |
| Docker VM memory | 10,429,939,712 bytes, 12 CPUs | Pass |
| Ollama | 0.40.17; `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=2` | Pass |
| Models | `qwen3.5:4b` (3.3 GB), `bge-m3` (1.2 GB) | Pass |
| BGE-M3 embedding dimension | 1024 | Pass |
| pgvector in a container | Extension 0.8.7; cosine distance `[1,2,3]` vs `[1,2,4]` = 0.0085 | Pass |
| Container to host Ollama | `host.docker.internal` = 192.168.65.254; `/api/version` returned 0.40.17 | Pass (no bind-address change needed) |
| Free ports | **5432 in use** by a Windows `postgres` process; 3000, 6443, 8000, 8080, 9090 free | Attention |
| GPU at rest | RTX 2060, 6,144 MiB, 2,698 MiB used, 51 °C | Pass |
| Free RAM | 5 GB | Attention |

### 11.3 GPU temperature run (Step 6)

`qwen3.5:4b`, thinking off, prompt from Step 6, nvidia-smi sampled every 2 s.

| Measure | Value |
| --- | --- |
| Wall time including model load | 10.2 s |
| `ollama ps` | 3.1 GB, **100% GPU**, context 4096 |
| Temperature | 47 °C before, **peak 58 °C**, 50 °C after |
| VRAM used | 2.6 GB before, **5.5 GB** with the model loaded (of 6.1 GB) |
| Peak utilisation | 86 % |

The answer was correct and on topic. With the model loaded only about 0.6 GB of VRAM is left, so loading BGE-M3 at the same time will push part of a model to the CPU, as section 4 predicted. The 80 °C stop rule is far away for short runs; sustained batch temperatures are measured in the benchmark milestone.

### 11.4 Deviations and follow-ups

1. **Repository location.** The repo lives in `C:\Users\Mohamed\Desktop\PROJECTS\portfolio\Supplement_Science` at Mohamed's request, not on D:. C: has about 168 GB free, enough for the repo; Docker data and models stay at their defaults.
2. **Port 5432 is taken** by a Postgres installed on Windows for another project. The Compose stack publishes Postgres on host port **55432**, and every Supplement Science container, volume and network uses the `supsci-` prefix so nothing collides with the other project.
3. **Memory pressure.** Only 5 GB of RAM was free during the run. Close heavy apps before starting the kind cluster, or start Compose and kind one at a time.
4. **Verification script bug, fixed.** Helpers named `H` and `R` were overridden by PowerShell's built-in aliases `h` (Get-History) and `r` (Invoke-History); renamed to `Write-Section` and `Invoke-Check`.
5. **Two copies of uv** are installed (`%USERPROFILE%\.local\bin` 0.10.6 and winget 0.13.13); the older one comes first on PATH. Both work; remove one later if versions matter.
6. **Not run:** Step 8 kind smoke test (optional); the real cluster is created by Terraform.
