"""Minimal client for the Ollama server on the Windows host (ADR-022)."""

import hashlib
import json
import os
import sqlite3
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from supsci.config import get_settings

# Models that accept Ollama's `think` switch; for these we turn thinking off so
# answers are short and timings comparable.
THINKING_MODELS = ("qwen3",)


@dataclass(frozen=True)
class ChatResult:
    content: str
    output_tokens: int
    generate_seconds: float
    total_seconds: float

    @property
    def tokens_per_second(self) -> float:
        return self.output_tokens / self.generate_seconds if self.generate_seconds else 0.0


def chat(
    model: str,
    system: str,
    user: str,
    *,
    schema: dict[str, Any] | None = None,
    temperature: float = 0.0,
    num_gpu: int | None = None,
    timeout: float = 300.0,
    num_ctx: int = 4096,
) -> ChatResult:
    body: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "stream": False,
        # A fixed seed with temperature 0 makes repeated runs match as far as the GPU allows.
        # num_predict caps a runaway answer (a quote repeated until the timeout).
        "options": {"temperature": temperature, "num_ctx": num_ctx, "seed": 0, "num_predict": 768},
    }
    if num_gpu is not None:
        body["options"]["num_gpu"] = num_gpu  # GPU layers; the rest run on the CPU
    if schema is not None:
        body["format"] = schema
    if model.startswith(THINKING_MODELS):
        body["think"] = False
    cached = _cache_get(body)
    if cached is not None:
        return ChatResult(content=cached, output_tokens=0, generate_seconds=0, total_seconds=0)
    wait_for_cool_gpu()
    url = f"{get_settings().ollama_url}/api/chat"
    try:
        resp = httpx.post(url, json=body, timeout=timeout)
    except httpx.TimeoutException:
        resp = httpx.post(url, json=body, timeout=timeout)  # one retry: a stuck runner restarts
    resp.raise_for_status()
    data = resp.json()
    _cache_put(body, data["message"]["content"])
    return ChatResult(
        content=data["message"]["content"],
        output_tokens=int(data.get("eval_count", 0)),
        generate_seconds=data.get("eval_duration", 0) / 1e9,
        total_seconds=data.get("total_duration", 0) / 1e9,
    )


def embed(model: str, texts: list[str], timeout: float = 300.0) -> list[list[float]]:
    resp = httpx.post(
        f"{get_settings().ollama_url}/api/embed",
        json={"model": model, "input": texts},
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json()["embeddings"]


# Optional answer cache (set SUPSCI_LLM_CACHE to a file path). With temperature 0 and a fixed
# seed an answer depends only on the request, so evaluation re-runs after a rule change reuse
# every model answer and finish in seconds; only a changed prompt asks the model again. GPU
# layers (num_gpu) are left out of the key: they change speed, not the intended answer.


def _cache_key(body: dict[str, Any]) -> str:
    keyed = {**body, "options": {k: v for k, v in body["options"].items() if k != "num_gpu"}}
    return hashlib.sha256(json.dumps(keyed, sort_keys=True).encode("utf-8")).hexdigest()


def _cache_db() -> sqlite3.Connection | None:
    path = os.environ.get("SUPSCI_LLM_CACHE")
    if not path:
        return None
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS answer (key TEXT PRIMARY KEY, content TEXT NOT NULL)")
    return db


def _cache_get(body: dict[str, Any]) -> str | None:
    db = _cache_db()
    if db is None:
        return None
    with db:
        row = db.execute("SELECT content FROM answer WHERE key = ?", (_cache_key(body),)).fetchone()
    db.close()
    return None if row is None else str(row[0])


def _cache_put(body: dict[str, Any], content: str) -> None:
    db = _cache_db()
    if db is None:
        return
    with db:
        db.execute(
            "INSERT OR REPLACE INTO answer (key, content) VALUES (?, ?)",
            (_cache_key(body), content),
        )
    db.close()


# Thermal guard: Mohamed's limit is about 85 C. Before each model call, if the GPU is at or
# above GPU_PAUSE_AT, wait until it is back at GPU_RESUME_AT. Off when nvidia-smi is missing.
GPU_PAUSE_AT = int(os.environ.get("SUPSCI_GPU_PAUSE_AT", "78"))
GPU_RESUME_AT = int(os.environ.get("SUPSCI_GPU_RESUME_AT", "68"))


def gpu_temperature() -> int | None:
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        return int(out.stdout.strip().splitlines()[0])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def wait_for_cool_gpu() -> None:
    temp = gpu_temperature()
    if temp is None or temp < GPU_PAUSE_AT:
        return
    while temp is not None and temp > GPU_RESUME_AT:
        time.sleep(5)
        temp = gpu_temperature()
