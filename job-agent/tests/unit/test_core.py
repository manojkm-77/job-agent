"""Tests for core config, logging and http utilities."""
from __future__ import annotations

import logging

import httpx

from jobagent.core.config import Settings, get_settings
from jobagent.core.http import async_retry, make_async_client
from jobagent.core.logging import configure_logging, get_logger


def test_settings_defaults():
    s = Settings()
    assert 0.0 <= s.match_threshold <= 1.0
    assert s.ai_provider in {"stub", "openai", "gemini"}
    assert s.schedule_interval_minutes >= 1


def test_get_settings_cached_and_creates_dirs():
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2  # lru_cache
    from jobagent.core.config import DATA_DIR

    assert DATA_DIR.exists()


def test_logging_configures_once():
    configure_logging("DEBUG")
    log = get_logger("jobagent.test")
    assert isinstance(log, logging.Logger)
    # Second call must not add duplicate handlers.
    before = len(logging.getLogger().handlers)
    configure_logging("INFO")
    after = len(logging.getLogger().handlers)
    assert before == after


def test_make_async_client_sets_user_agent():
    client = make_async_client()
    assert "User-Agent" in client.headers
    assert client.headers["User-Agent"].startswith("jobagent")


async def test_async_retry_reraises_after_attempts():
    calls = {"n": 0}

    @async_retry(attempts=3, base_wait=0.001)
    async def always_timeout():
        calls["n"] += 1
        raise httpx.TimeoutException("boom")

    try:
        await always_timeout()
        assert False, "should have raised"
    except httpx.TimeoutException:
        pass
    assert calls["n"] == 3


async def test_async_retry_succeeds_after_transient_failure():
    calls = {"n": 0}

    @async_retry(attempts=3, base_wait=0.001)
    async def flaky():
        calls["n"] += 1
        if calls["n"] < 2:
            raise httpx.ConnectError("temporary")
        return "ok"

    assert await flaky() == "ok"
    assert calls["n"] == 2
