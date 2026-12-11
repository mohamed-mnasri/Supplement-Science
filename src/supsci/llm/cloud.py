"""Free-tier cloud models behind one small router (M6).

Providers speak the OpenAI chat-completions format: Groq natively and Gemini through its
OpenAI-compatible endpoint, so one httpx client serves both and no SDK is added.

- Keys come only from the environment (`GROQ_API_KEY`, `GEMINI_API_KEY`); a provider without a
  key is skipped. Keys are never logged.
- Order: `SUPSCI_CLOUD_ORDER` (default "gemini,groq": Flash-Lite matched gpt-oss-120b on a
  14-claim comparison with more free quota; Groq is the fallback); `SUPSCI_CLOUD=0` turns cloud off.
- Free-tier protection: a per-provider daily request budget (`SUPSCI_<P>_DAILY`) counted in a
  local SQLite file, bounded retries on 429/5xx, and a provider that returns a daily-quota 429
  is parked until the next UTC day. When every provider fails, `cloud_chat` returns None and
  the caller falls back to the local model. Paid models are never configured.
- Answers are cached by request hash (same file), so the same evidence is never sent twice.
"""

import hashlib
import json
import os
import sqlite3
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    model: str
    key_env: str
    daily: int  # our own request budget, below the provider's free limit
    extra: dict[str, Any]
    daily_tokens: int = 10**9  # our own token budget (Groq's free tier caps tokens per day)


def providers() -> list[Provider]:
    known = {
        "groq": Provider(
            "groq",
            "https://api.groq.com/openai/v1",
            os.environ.get("SUPSCI_GROQ_MODEL", "openai/gpt-oss-120b"),
            "GROQ_API_KEY",
            int(os.environ.get("SUPSCI_GROQ_DAILY", "300")),
            {"reasoning_effort": os.environ.get("SUPSCI_GROQ_REASONING", "medium")},
            # Free tier: 1,000 requests and 200,000 tokens a day, 8,000 tokens a minute.
            int(os.environ.get("SUPSCI_GROQ_DAILY_TOKENS", "180000")),
        ),
        # Gemini free tier (checked 2026-12-11 with his key): gemini-3.8-flash and
        # gemini-3.5-flash-lite answer; Pro models have no free quota. Flash allows only about
        # 20 requests a day, Flash-Lite several hundred, so Flash-Lite is the default fallback.
        "gemini": Provider(
            "gemini",
            "https://generativelanguage.googleapis.com/v1beta/openai",
            os.environ.get("SUPSCI_GEMINI_MODEL", "gemini-3.5-flash-lite"),
            "GEMINI_API_KEY",
            int(os.environ.get("SUPSCI_GEMINI_DAILY", "300")),
            {},
        ),
        "gemini_flash": Provider(
            "gemini_flash",
            "https://generativelanguage.googleapis.com/v1beta/openai",
            os.environ.get("SUPSCI_GEMINI_FLASH_MODEL", "gemini-3.8-flash"),
            "GEMINI_API_KEY",
            int(os.environ.get("SUPSCI_GEMINI_FLASH_DAILY", "15")),
            {},
        ),
    }
    if os.environ.get("SUPSCI_CLOUD", "1") == "0":
        return []
    order = os.environ.get("SUPSCI_CLOUD_ORDER", "gemini,groq").split(",")
    return [known[n.strip()] for n in order if n.strip() in known]


def missing_keys() -> list[str]:
    return [p.key_env for p in providers() if not os.environ.get(p.key_env)]


@dataclass(frozen=True)
class CloudResult:
    content: str
    provider: str
    model: str
    cached: bool
    prompt_tokens: int
    completion_tokens: int


def _db() -> sqlite3.Connection:
    path = Path(os.environ.get("SUPSCI_CLOUD_DB", ".cache/cloud.sqlite"))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS answer (key TEXT PRIMARY KEY, content TEXT, meta TEXT)")
    db.execute(
        "CREATE TABLE IF NOT EXISTS usage (day TEXT, provider TEXT, requests INT, "
        "prompt_tokens INT, completion_tokens INT, parked INT, PRIMARY KEY (day, provider))"
    )
    return db


def _today() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d")


def usage(day: str | None = None) -> dict[str, dict[str, int]]:
    db = _db()
    rows = db.execute(
        "SELECT provider, requests, prompt_tokens, completion_tokens, parked FROM usage "
        "WHERE day = ?",
        (day or _today(),),
    ).fetchall()
    db.close()
    return {
        r[0]: {"requests": r[1], "prompt_tokens": r[2], "completion_tokens": r[3], "parked": r[4]}
        for r in rows
    }


def _count(p: Provider, prompt: int = 0, completion: int = 0, park: bool = False) -> None:
    db = _db()
    with db:
        db.execute(
            "INSERT INTO usage VALUES (?, ?, 1, ?, ?, ?) ON CONFLICT (day, provider) DO UPDATE "
            "SET requests = requests + 1, prompt_tokens = prompt_tokens + excluded.prompt_tokens,"
            " completion_tokens = completion_tokens + excluded.completion_tokens,"
            " parked = max(parked, excluded.parked)",
            (_today(), p.name, prompt, completion, int(park)),
        )
    db.close()


def _available(p: Provider) -> bool:
    if not os.environ.get(p.key_env):
        return False
    u = usage().get(p.name)
    return u is None or (
        not u["parked"]
        and u["requests"] < p.daily
        and u["prompt_tokens"] + u["completion_tokens"] < p.daily_tokens
    )


def _key(p: Provider, body: dict[str, Any]) -> str:
    raw = json.dumps({"provider": p.name, **body}, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _call(p: Provider, body: dict[str, Any], retries: int = 3) -> dict[str, Any] | None:
    headers = {"Authorization": f"Bearer {os.environ[p.key_env]}"}
    for attempt in range(retries + 1):
        try:
            resp = httpx.post(
                f"{p.base_url}/chat/completions", json=body, headers=headers, timeout=120
            )
        except httpx.HTTPError:
            time.sleep(5 * (attempt + 1))
            continue
        if resp.status_code == 200:
            return resp.json()
        text = resp.text.lower()
        if resp.status_code == 429:
            daily = "per day" in text or "daily" in text or "perday" in text
            wait = float(resp.headers.get("retry-after", "0") or 0)
            if daily or wait > 90:
                _count(p, park=True)  # parked until the next UTC day
                return None
            time.sleep(max(wait, 15 * (attempt + 1)))
            continue
        if resp.status_code >= 500:
            time.sleep(10 * (attempt + 1))
            continue
        return None  # 400/401/403/404: a request or key problem; retrying will not help
    return None


def cloud_chat(
    system: str, user: str, *, schema: dict[str, Any], name: str = "answer"
) -> CloudResult | None:
    """First available provider's JSON answer, or None (the caller falls back to local)."""
    for p in providers():
        body: dict[str, Any] = {
            "model": p.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": name, "schema": schema},
            },
            **p.extra,
        }
        key = _key(p, body)
        db = _db()
        row = db.execute("SELECT content FROM answer WHERE key = ?", (key,)).fetchone()
        db.close()
        if row is not None:
            return CloudResult(row[0], p.name, p.model, True, 0, 0)
        if not _available(p):
            continue
        data = _call(p, body)
        if data is None:
            continue
        try:
            content = data["choices"][0]["message"]["content"]
            json.loads(content)
        except (KeyError, IndexError, TypeError, ValueError):
            _count(p)
            continue
        u = data.get("usage") or {}
        pt, ct = int(u.get("prompt_tokens", 0)), int(u.get("completion_tokens", 0))
        _count(p, pt, ct)
        db = _db()
        with db:
            db.execute(
                "INSERT OR REPLACE INTO answer VALUES (?, ?, ?)",
                (key, content, json.dumps({"provider": p.name, "model": p.model})),
            )
        db.close()
        return CloudResult(content, p.name, p.model, False, pt, ct)
    return None
