"""Tests for the AI provider layer."""
from __future__ import annotations

from jobagent.ai.provider import (
    GeminiProvider,
    LLMError,
    Message,
    OpenAIProvider,
    StubProvider,
    build_provider,
)
from jobagent.core.config import Settings


async def test_stub_generate_generic():
    p = StubProvider()
    out = await p.generate("Summarize: I built APIs in Python")
    assert "offline-stub" in out
    assert "Python" in out


async def test_stub_cover_letter_detection():
    p = StubProvider()
    out = await p.generate("Write a cover letter for a backend role", system="cover letter")
    assert "Dear Hiring Team" in out
    assert "Sincerely" in out


async def test_build_provider_defaults_to_stub():
    s = Settings(ai_provider="stub")
    p = build_provider(s)
    assert isinstance(p, StubProvider)
    assert p.name == "stub"


async def test_build_provider_falls_back_when_key_missing():
    # openai selected but no key -> graceful fallback to stub
    s = Settings(ai_provider="openai", openai_api_key="")
    p = build_provider(s)
    assert isinstance(p, StubProvider)


async def test_build_provider_unknown_falls_back():
    s = Settings(ai_provider="does-not-exist")
    assert isinstance(build_provider(s), StubProvider)


def test_openai_provider_requires_key():
    try:
        OpenAIProvider(Settings(ai_provider="openai", openai_api_key=""))
        assert False
    except LLMError:
        pass


def test_gemini_provider_requires_key():
    try:
        GeminiProvider(Settings(ai_provider="gemini", gemini_api_key=""))
        assert False
    except LLMError:
        pass


async def test_message_dataclass_roundtrip():
    m = Message("user", "hello")
    assert m.role == "user" and m.content == "hello"
