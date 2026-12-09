"""Minimal client for the Ollama server on the Windows host (ADR-022)."""

from dataclasses import dataclass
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
) -> ChatResult:
    body: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "stream": False,
        # A fixed seed with temperature 0 makes repeated runs match as far as the GPU allows.
        "options": {"temperature": temperature, "num_ctx": 4096, "seed": 0},
    }
    if num_gpu is not None:
        body["options"]["num_gpu"] = num_gpu  # GPU layers; the rest run on the CPU
    if schema is not None:
        body["format"] = schema
    if model.startswith(THINKING_MODELS):
        body["think"] = False
    resp = httpx.post(f"{get_settings().ollama_url}/api/chat", json=body, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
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
