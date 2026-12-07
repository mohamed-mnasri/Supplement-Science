#!/usr/bin/env bash
# Supplement Science - Phase 3 read-only environment inspection (WSL2 side)
# Run in: WSL2 Bash (your normal user, no sudo). Changes nothing.
# Usage:  bash inspect-wsl.sh > ~/supsci-wsl-inspect.txt 2>&1
s() { printf '\n===== %s =====\n' "$1"; }
r() { printf -- '--- %s\n' "$1"; shift; "$@" 2>&1 || echo "(exit $? / not available)"; }
v() { for t in "$@"; do printf -- '--- %s: ' "$t"; if command -v "$t" >/dev/null; then command -v "$t"; "$t" --version 2>&1 | head -3; else echo 'not found'; fi; done; }
s 'Linux';      r 'os-release' cat /etc/os-release; r 'kernel' uname -r; r 'systemd' ps -p 1 -o comm=
s 'CPU / RAM';  r 'cores' nproc; r 'memory' free -h; r 'cpu model' sh -c "grep -m1 'model name' /proc/cpuinfo"
s 'GPU';        r 'nvidia-smi' nvidia-smi; r 'CUDA libs visible' sh -c 'ls /usr/lib/wsl/lib 2>/dev/null | head'
s 'Disk';       r 'home and root' df -h "$HOME" /
s 'Docker';     v docker; r 'docker info' docker info --format 'Server {{.ServerVersion}} | OS {{.OperatingSystem}} | CPUs {{.NCPU}} | Mem {{.MemTotal}} | Cgroup {{.CgroupVersion}} | Runtimes {{.Runtimes}}'
                r 'docker context' docker context ls; r 'containers' docker ps -a --format '{{.Names}}  {{.Image}}  {{.Status}}  {{.Ports}}'
                r 'volumes' docker volume ls; r 'GPU in containers (nvidia runtime present?)' sh -c "docker info 2>/dev/null | grep -i -E 'runtimes|nvidia'"
s 'Languages and tools'; v python3 python3.11 python3.12 python3.13 pip3 uv pipx poetry git make gcc
s 'Data and AI tools';   v psql ollama dbt
                r 'ollama models' ollama list
s 'Kubernetes and IaC';  v kubectl kind k3d minikube helm terraform kustomize
                r 'kube contexts' kubectl config get-contexts
s 'Virtual environments and projects'; r 'projects dir' ls -la "$HOME/projects"; r 'venvs under home (depth 3)' sh -c "find \"$HOME\" -maxdepth 3 -name pyvenv.cfg 2>/dev/null | head -20"
s 'Listening ports of interest'; r 'ports' sh -c "ss -ltn | grep -E ':(80|443|3000|5432|6443|8000|8080|9090|11434)\b' || echo none"
