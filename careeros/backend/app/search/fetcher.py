"""Async HTTP fetcher with retries, timeouts and rate limiting.

Wraps httpx.AsyncClient so every source can simply request a URL and
get a normalized response object back. Transient failures (network
errors, 429, 5xx) are retried with exponential backoff honouring
Retry-After headers.
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

import httpx

from .rate_limiter import RateLimiter


class RetryExhausted(Exception):
    """Raised when all retry attempts for a request have failed."""


@dataclass
class FetchResponse:
    url: str
    status_code: int
    headers: Dict[str, str] = field(default_factory=dict)
    text: str = ""
    _json: Optional[Any] = None
    ok: bool = False

    def json(self, default=None):
        if self._json is not None:
            return self._json
        try:
            return json.loads(self.text)
        except (ValueError, TypeError):
            return default


@dataclass
class FetchRequest:
    url: str
    method: str = "GET"
    params: Optional[Dict[str, Any]] = None
    headers: Optional[Dict[str, str]] = None
    json_body: Optional[Any] = None


class Fetcher:
    def __init__(
        self,
        rate_limiter: Optional[RateLimiter] = None,
        timeout: float = 15.0,
        max_retries: int = 3,
        user_agent: str = "CareerOS-SearchAgent/1.0",
    ) -> None:
        self.rate_limiter = rate_limiter or RateLimiter()
        self.timeout = timeout
        self.max_retries = max(0, int(max_retries))
        self.user_agent = user_agent
        self._client: Optional[httpx.AsyncClient] = None

    async def _client_get(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=self.timeout,
                follow_redirects=True,
                headers={"User-Agent": self.user_agent},
            )
        return self._client

    async def close(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def fetch(self, req: FetchRequest) -> FetchResponse:
        client = await self._client_get()
        last_exc: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            await self.rate_limiter.acquire(req.url)
            try:
                resp = await client.request(
                    req.method,
                    req.url,
                    params=req.params,
                    headers=req.headers,
                    json=req.json_body,
                )
            except (httpx.TransportError, httpx.TimeoutException, asyncio.TimeoutError) as exc:
                last_exc = exc
                if attempt >= self.max_retries:
                    break
                await asyncio.sleep(self._backoff(attempt, None))
                continue

            headers = {k.lower(): v for k, v in resp.headers.items()}
            fetch_resp = FetchResponse(
                url=str(resp.url),
                status_code=resp.status_code,
                headers=headers,
                text=resp.text,
                ok=resp.is_success,
            )
            if resp.is_success:
                try:
                    fetch_resp._json = resp.json()
                except Exception:
                    fetch_resp._json = None
                return fetch_resp

            # Honor Retry-After for 429 / 503.
            retry_after = self._retry_after(headers)
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                await asyncio.sleep(retry_after or self._backoff(attempt, None))
                continue

            # Non-retryable status -> return the response, let caller decide.
            return fetch_resp

        raise RetryExhausted(
            f"Request to {req.url} failed after {self.max_retries + 1} attempts: {last_exc}"
        )

    @staticmethod
    def _backoff(attempt: int, retry_after: Optional[float]) -> float:
        if retry_after:
            return float(retry_after)
        return min(30.0, 0.5 * (2 ** attempt)) + 0.0

    @staticmethod
    def _retry_after(headers: Dict[str, str]) -> Optional[float]:
        raw = headers.get("retry-after")
        if not raw:
            return None
        try:
            return float(raw)
        except ValueError:
            return None
