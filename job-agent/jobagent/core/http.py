"""Retry helpers built on tenacity, plus a small async HTTP client factory."""
from __future__ import annotations

from typing import Any

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from .config import get_settings
from .logging import get_logger

log = get_logger(__name__)

# Exceptions worth retrying on for network operations.
RETRYABLE_HTTP = (
    httpx.TimeoutException,
    httpx.ConnectError,
    httpx.RemoteProtocolError,
    httpx.ReadError,
)


def async_retry(attempts: int = 3, base_wait: float = 1.0):
    """Decorator factory: retry an async callable on transient network errors."""

    return retry(
        reraise=True,
        stop=stop_after_attempt(attempts),
        wait=wait_exponential(multiplier=base_wait, min=base_wait, max=base_wait * 10),
        retry=retry_if_exception_type(RETRYABLE_HTTP),
    )


def make_async_client(**kwargs: Any) -> httpx.AsyncClient:
    """Create an httpx.AsyncClient pre-configured with app defaults."""
    settings = get_settings()
    headers = kwargs.pop("headers", {})
    headers.setdefault("User-Agent", settings.user_agent)
    return httpx.AsyncClient(
        timeout=kwargs.pop("timeout", settings.http_timeout),
        headers=headers,
        follow_redirects=kwargs.pop("follow_redirects", True),
        **kwargs,
    )
