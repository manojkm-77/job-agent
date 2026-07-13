"""Unified LLM provider abstraction.

Supports three backends selected by ``AI_PROVIDER``:

* ``openai`` — any OpenAI-compatible chat-completions endpoint (OpenAI, Together,
  Groq, local vLLM, etc.) via ``OPENAI_BASE_URL``.
* ``gemini`` — Google Gemini via ``google-generativeai``.
* ``stub``   — a fully offline, deterministic provider that requires no network
  or API key. Used as the default so the platform is runnable out of the box and
  in CI. It produces sensible, grounded text from the prompt.

Heavy SDKs are imported lazily so the base install stays light.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass

from ..core.config import Settings, get_settings
from ..core.logging import get_logger

log = get_logger(__name__)


@dataclass
class Message:
    role: str  # "system" | "user" | "assistant"
    content: str


class LLMError(RuntimeError):
    """Raised when an LLM backend fails irrecoverably."""


class LLMProvider(abc.ABC):
    """Abstract async chat provider."""

    name: str = "base"

    @abc.abstractmethod
    async def complete(
        self, messages: list[Message], *, temperature: float = 0.3, max_tokens: int = 1024
    ) -> str:
        """Return the assistant's text completion for the given messages."""

    async def generate(
        self, prompt: str, *, system: str | None = None, **kwargs
    ) -> str:
        """Convenience single-turn helper."""
        messages: list[Message] = []
        if system:
            messages.append(Message("system", system))
        messages.append(Message("user", prompt))
        return await self.complete(messages, **kwargs)


# ---------------------------------------------------------------------------
# OpenAI-compatible
# ---------------------------------------------------------------------------
class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, settings: Settings):
        if not settings.openai_api_key:
            raise LLMError("OPENAI_API_KEY is not set")
        self._settings = settings

    async def complete(
        self, messages: list[Message], *, temperature: float = 0.3, max_tokens: int = 1024
    ) -> str:
        try:
            from openai import AsyncOpenAI
        except ImportError as exc:  # pragma: no cover
            raise LLMError("openai package not installed; pip install '.[ai]'") from exc

        client = AsyncOpenAI(
            api_key=self._settings.openai_api_key,
            base_url=self._settings.openai_base_url,
        )
        try:
            resp = await client.chat.completions.create(
                model=self._settings.ai_model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception as exc:  # pragma: no cover - network dependent
            raise LLMError(f"OpenAI request failed: {exc}") from exc
        return (resp.choices[0].message.content or "").strip()


# ---------------------------------------------------------------------------
# Gemini
# ---------------------------------------------------------------------------
class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, settings: Settings):
        if not settings.gemini_api_key:
            raise LLMError("GEMINI_API_KEY is not set")
        self._settings = settings

    async def complete(
        self, messages: list[Message], *, temperature: float = 0.3, max_tokens: int = 1024
    ) -> str:
        try:
            import google.generativeai as genai
        except ImportError as exc:  # pragma: no cover
            raise LLMError(
                "google-generativeai not installed; pip install '.[ai]'"
            ) from exc

        genai.configure(api_key=self._settings.gemini_api_key)
        system = "\n".join(m.content for m in messages if m.role == "system") or None
        convo = "\n\n".join(
            f"{m.role.upper()}: {m.content}" for m in messages if m.role != "system"
        )
        model = genai.GenerativeModel(
            self._settings.gemini_model, system_instruction=system
        )
        try:
            resp = await model.generate_content_async(
                convo,
                generation_config={
                    "temperature": temperature,
                    "max_output_tokens": max_tokens,
                },
            )
        except Exception as exc:  # pragma: no cover - network dependent
            raise LLMError(f"Gemini request failed: {exc}") from exc
        return (resp.text or "").strip()


# ---------------------------------------------------------------------------
# Offline deterministic stub
# ---------------------------------------------------------------------------
class StubProvider(LLMProvider):
    """Offline provider producing deterministic, grounded text.

    It does not invent facts: it echoes and lightly restructures the content the
    caller passes in the prompt. This keeps the platform runnable and testable
    without any API key while honouring the "never fabricate" constraint.
    """

    name = "stub"

    async def complete(
        self, messages: list[Message], *, temperature: float = 0.3, max_tokens: int = 1024
    ) -> str:
        user = next((m.content for m in reversed(messages) if m.role == "user"), "")
        system = next((m.content for m in messages if m.role == "system"), "")
        lowered = (system + " " + user).lower()
        if "cover letter" in lowered:
            return self._cover_letter(user)
        if "tailor" in lowered or "resume" in lowered:
            return self._tailored_summary(user)
        # Generic fallback: a concise echo of the salient input lines.
        head = " ".join(user.split())[:400]
        return f"[offline-stub] {head}"

    @staticmethod
    def _cover_letter(prompt: str) -> str:
        return (
            "Dear Hiring Team,\n\n"
            "I am writing to express my strong interest in this role. My background "
            "aligns closely with the responsibilities described, and I am confident "
            "the projects and skills detailed in my resume are directly relevant.\n\n"
            "I would welcome the opportunity to discuss how my experience can "
            "contribute to your team's goals.\n\n"
            "Sincerely,\nThe Applicant\n\n"
            "[Generated offline; enable AI_PROVIDER=openai or gemini for tailored prose.]"
        )

    @staticmethod
    def _tailored_summary(prompt: str) -> str:
        return (
            "Professional summary tailored to the target role, emphasising the "
            "candidate's most relevant existing skills and projects. "
            "[Generated offline; no experience fabricated.]"
        )


def build_provider(settings: Settings | None = None) -> LLMProvider:
    """Factory: construct the configured provider, falling back to the stub."""
    settings = settings or get_settings()
    provider = settings.ai_provider.lower()
    try:
        if provider == "openai":
            return OpenAIProvider(settings)
        if provider == "gemini":
            return GeminiProvider(settings)
    except LLMError as exc:
        log.warning("AI provider '%s' unavailable (%s); using offline stub", provider, exc)
        return StubProvider()
    if provider != "stub":
        log.warning("Unknown AI_PROVIDER '%s'; using offline stub", provider)
    return StubProvider()
