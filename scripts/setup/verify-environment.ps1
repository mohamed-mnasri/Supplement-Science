# Supplement Science - Phase 4 environment verification
# Run in: Windows PowerShell (normal user), from the repo folder or wherever this file is.
# What it does: prints tool versions, checks Docker, pgvector, Ollama, ports and GPU.
# It starts ONE temporary Postgres container and deletes it at the end. Nothing else changes.
# Usage:  powershell -ExecutionPolicy Bypass -File .\verify-environment.ps1
$out = Join-Path ([Environment]::GetFolderPath('Desktop')) 'supsci-verify.txt'
function H($t) { "`n===== $t =====" }
function R($label, [scriptblock]$cmd) { "--- $label"; try { & $cmd 2>&1 | Out-String -Width 200 } catch { "FAILED: $($_.Exception.Message)" } }
& {
  H 'Versions'
  R 'git' { git --version }
  R 'uv' { uv --version }
  R 'uv-managed Python 3.13' { uv python find 3.13 }
  R 'terraform' { terraform -version }
  R 'kind' { kind version }
  R 'kubectl' { kubectl version --client }
  R 'docker' { docker version --format 'client {{.Client.Version}} / server {{.Server.Version}}' }
  R 'ollama' { ollama --version }
  H 'Docker VM memory (should be about 10 GB)'
  R 'docker info' { docker info --format 'CPUs {{.NCPU}} | Memory {{.MemTotal}} bytes | OS {{.OperatingSystem}}' }
  R '.wslconfig' { Get-Content (Join-Path $env:USERPROFILE '.wslconfig') }
  H 'Ollama settings and models'
  R 'env vars' { 'OLLAMA_NUM_PARALLEL=' + [Environment]::GetEnvironmentVariable('OLLAMA_NUM_PARALLEL','User'); 'OLLAMA_MAX_LOADED_MODELS=' + [Environment]::GetEnvironmentVariable('OLLAMA_MAX_LOADED_MODELS','User') }
  R 'ollama list' { ollama list }
  R 'embedding dimension for bge-m3 (expect 1024)' { $r = Invoke-RestMethod -Uri http://localhost:11434/api/embed -Method Post -ContentType 'application/json' -Body '{"model":"bge-m3","input":"creatine monohydrate"}'; $r.embeddings[0].Count }
  H 'pgvector container test'
  R 'start' { docker run -d --name supsci-pgtest -e POSTGRES_PASSWORD=smoketest -p 55432:5432 pgvector/pgvector:pg17 }
  Start-Sleep -Seconds 8
  R 'pgvector extension' { docker exec supsci-pgtest psql -U postgres -tAc "CREATE EXTENSION IF NOT EXISTS vector; SELECT 'pgvector ' || extversion FROM pg_extension WHERE extname='vector'; SELECT '[1,2,3]'::vector <=> '[1,2,4]'::vector AS cosine_distance;" }
  R 'container reaches Ollama on the host' { docker exec supsci-pgtest sh -c "getent hosts host.docker.internal" ; docker run --rm curlimages/curl:latest -s -m 5 http://host.docker.internal:11434/api/version }
  R 'remove test container' { docker rm -f supsci-pgtest }
  H 'Ports that must be free (no rows = good)'
  R 'listening' { Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -in 3000,5432,6443,8000,8080,9090 } | Select-Object LocalAddress, LocalPort, @{n='Process';e={(Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).ProcessName}} }
  H 'GPU now'
  R 'nvidia-smi' { nvidia-smi --query-gpu=name,memory.total,memory.used,temperature.gpu,utilization.gpu --format=csv }
  R 'free RAM' { Get-CimInstance Win32_OperatingSystem | Select-Object @{n='FreeRAM_GB';e={[math]::Round($_.FreePhysicalMemory/1MB,1)}} }
} *> $out
"Report written to $out"
