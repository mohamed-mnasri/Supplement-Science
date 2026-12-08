"""A polite HTTP client for public APIs: request spacing plus retry with backoff and jitter.

Source rate limits are often undocumented (DSLD), so every client waits `min_interval`
seconds between requests and retries temporary failures (timeouts, 429, 5xx).
"""

import random
import time
from collections.abc import Callable
from typing import Any

import httpx

RETRY_STATUS = {429, 500, 502, 503, 504}


def _retry_after(resp: httpx.Response) -> float:
    try:
        return float(resp.headers.get("Retry-After", 0))
    except ValueError:
        return 0.0


class PoliteClient:
    def __init__(
        self,
        base_url: str,
        *,
        min_interval: float = 0.5,
        max_attempts: int = 5,
        backoff_base: float = 1.0,
        max_interval: float = 5.0,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            transport=transport,
            headers={"User-Agent": "supsci-research-client"},
        )
        self.min_interval = min_interval
        self.base_interval = min_interval
        self._ok_streak = 0
        self.max_attempts = max_attempts
        self.backoff_base = backoff_base
        self.max_interval = max_interval
        self._sleep = sleep
        self._last_request = 0.0
        self.requests_made = 0
        self.retries = 0

    def _wait_turn(self) -> None:
        gap = time.monotonic() - self._last_request
        if gap < self.min_interval:
            self._sleep(self.min_interval - gap)
        self._last_request = time.monotonic()

    def get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """GET and parse JSON. Retries temporary failures; raises after `max_attempts`."""
        return self._get(path, params).json()

    def get_text(self, path: str, params: dict[str, Any] | None = None) -> str:
        """GET and return the body as text, with the same retry rules."""
        return self._get(path, params).text

    def _get(self, path: str, params: dict[str, Any] | None) -> httpx.Response:
        for attempt in range(1, self.max_attempts + 1):
            self._wait_turn()
            self.requests_made += 1
            try:
                resp = self._client.get(path, params=params)
                if resp.status_code not in RETRY_STATUS:
                    resp.raise_for_status()
                    self._speed_back_up()
                    return resp
                error: Exception = httpx.HTTPStatusError(
                    f"status {resp.status_code}", request=resp.request, response=resp
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                error = exc
            if attempt == self.max_attempts:
                raise error
            self.retries += 1
            # Exponential backoff (1 s, 2 s, 4 s ...) plus up to 50% random jitter.
            delay = self.backoff_base * 2 ** (attempt - 1)
            if isinstance(error, httpx.HTTPStatusError) and error.response.status_code == 429:
                # The server says "too many requests": slow down for the rest of the run,
                # and wait at least as long as its Retry-After header asks.
                self.min_interval = min(self.min_interval * 2 or 1.0, self.max_interval)
                self._ok_streak = 0
                delay = max(delay, _retry_after(error.response))
            self._sleep(delay * (1 + random.random() / 2))
        raise AssertionError("unreachable")

    def _speed_back_up(self) -> None:
        """After 20 successes in a row, move the spacing a quarter of the way back to normal."""
        self._ok_streak += 1
        if self._ok_streak >= 20 and self.min_interval > self.base_interval:
            self.min_interval = max(self.base_interval, self.min_interval * 0.75)
            self._ok_streak = 0

    def close(self) -> None:
        self._client.close()
