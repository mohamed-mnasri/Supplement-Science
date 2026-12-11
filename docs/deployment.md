# Deployment

Two ways to run the web app, both local and free. In both, PostgreSQL + pgvector runs in Docker
Compose (`supsci-postgres`, port 55432) and Ollama runs on the Windows host with its models.

## 1. Development (no Kubernetes)

`uv run supsci serve`: see [setup.md](setup.md).

## 2. Local Kubernetes, managed by Terraform

```
Windows host
├── Ollama :11434 (qwen3.5:4b, bge-m3)          ◄──┐
├── Docker Desktop                                 │ host.docker.internal
│   ├── supsci-postgres :55432 (Compose)        ◄──┤ (verified from inside a pod)
│   └── kind node "supsci-control-plane"           │
│       └── namespace supsci                       │
│           ├── Deployment supsci-app (1 replica) ─┘  image supsci-app:local
│           ├── Service supsci-app :8000              (loaded with kind, no registry)
│           ├── ConfigMap supsci-app (host, port, db, user, Ollama URL)
│           └── Secret supsci-db (password, from TF_VAR_postgres_password)
└── kubectl port-forward → http://127.0.0.1:8080
```

| File | What |
| --- | --- |
| `Dockerfile`, `.dockerignore` | Python 3.13 slim + uv, locked runtime dependencies only, non-root user, uvicorn on :8000 (≈440 MB) |
| `infra/kind-cluster.yaml` | Single-node kind cluster `supsci` |
| `infra/terraform/*.tf` | Kubernetes provider: namespace, ConfigMap, Secret, Deployment (1 replica, requests 100m/256Mi, limits 1 CPU/768Mi, liveness `/healthz`, readiness `/readyz` = database reachable), ClusterIP Service |

Prerequisites: Docker Desktop, kind, kubectl (ships with Docker Desktop), Terraform; the
database and Ollama running as in development.

```powershell
docker build -t supsci-app:local .
kind create cluster --config infra/kind-cluster.yaml          # once
kind load docker-image supsci-app:local --name supsci
$env:TF_VAR_postgres_password = (Select-String '^POSTGRES_PASSWORD=' .env).Line.Split('=',2)[1]
terraform -chdir=infra/terraform init
terraform -chdir=infra/terraform apply
kubectl --context kind-supsci -n supsci rollout status deploy/supsci-app
kubectl --context kind-supsci -n supsci port-forward svc/supsci-app 8080:8000
```

Open http://127.0.0.1:8080. After a code change: rebuild, `kind load` again, then
`kubectl --context kind-supsci -n supsci rollout restart deploy/supsci-app`.

**Shut down and clean up**

```powershell
terraform -chdir=infra/terraform destroy     # removes only the app resources
kind delete cluster --name supsci            # removes the cluster
```

Neither command touches `supsci-postgres`, its volume or Ollama.

**Verified on 2026-12-11:** image build; `terraform validate` and `apply` (5 resources); pod
Ready; `/healthz`, `/readyz` and `/api/products` through the port-forward; one `/api/ask` RAG
request answered with a verified quote (≈10 s); `terraform destroy` removed the namespace while
the database stayed up with all 31,031 passages. CI builds the image and validates Terraform.

**Limitations.** The password is stored in the Terraform state (local, gitignored) and in a
Kubernetes Secret (base64, not encrypted at rest in kind). `host.docker.internal` is a Docker
Desktop feature; on Linux the ConfigMap's host must be changed. The GPU temperature guard runs
where `nvidia-smi` is available: batch jobs (screening, embedding, evaluation) run on the host
and keep it; the containerised app cannot read the GPU temperature, so its interactive requests
(one short model call each) are not throttled. There is no hosted deployment, ingress, TLS,
autoscaling or monitoring stack.
