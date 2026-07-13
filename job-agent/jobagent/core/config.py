"""Application configuration loaded from environment variables / .env file."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root = two levels up from this file (jobagent/core/config.py -> job-agent/)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
ARTIFACT_DIR = DATA_DIR / "artifacts"


class Settings(BaseSettings):
    """Typed application settings. Values come from environment or a .env file."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str = "sqlite+aiosqlite:///./data/jobagent.db"

    # AI
    ai_provider: str = "stub"  # openai | gemini | stub
    ai_model: str = "gpt-4o-mini"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-flash"

    # Scoring
    match_threshold: float = Field(default=0.55, ge=0.0, le=1.0)

    # Automation
    auto_submit: bool = False
    headless: bool = True

    # Scheduler
    scheduler_enabled: bool = False
    schedule_interval_minutes: int = Field(default=60, ge=1)

    # Scrapers
    respect_robots: bool = True
    http_timeout: float = 20.0
    user_agent: str = "jobagent/0.1 (+https://example.com/bot)"

    def ensure_dirs(self) -> None:
        """Create runtime directories if they do not exist."""
        for d in (DATA_DIR, UPLOAD_DIR, ARTIFACT_DIR):
            d.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    settings = Settings()
    settings.ensure_dirs()
    return settings
