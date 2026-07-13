"""Per-host rate limiting for the Search Agent.

A simple sliding/minimum-interval limiter keyed by request host so that
we do not overwhelm any single source while still allowing concurrency
across different hosts.
"""
from __future__ import annotations

import asyncio
import time
from typing import Dict
from urllib.parse import urlparse


class RateLimiter:
    def __init__(self, min_interval: float = 1.0) -> None:
        # Seconds to wait between requests to the same host.
        self.min_interval = max(0.0, float(min_interval))
        self._last: Dict[str, float] = {}
        self._locks: Dict[str, asyncio.Lock] = {}
        self._global_lock = asyncio.Lock()

    @staticmethod
    def _host(url: str) -> str:
        try:
            return urlparse(url).netloc or url
        except Exception:
            return url

    def _lock_for(self, host: str) -> asyncio.Lock:
        lock = self._locks.get(host)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[host] = lock
        return lock

    async def acquire(self, url: str) -> None:
        if self.min_interval <= 0:
            return
        host = self._host(url)
        lock = self._lock_for(host)
        async with lock:
            now = time.monotonic()
            last = self._last.get(host)
            if last is not None:
                wait = self.min_interval - (now - last)
                if wait > 0:
                    await asyncio.sleep(wait)
            self._last[host] = time.monotonic()
