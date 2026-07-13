from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "CareerOS"
    app_env: str = "development"
    app_debug: bool = True
    app_port: int = 8000
    app_host: str = "0.0.0.0"

    database_url: str = "sqlite+aiosqlite:///./careeros.db"

    secret_key: str = "careeros-default-super-secret-key-change-me"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    log_level: str = "INFO"

    # --- Search Agent tuning ---
    search_rate_limit_per_host: float = 1.0
    search_request_timeout: float = 15.0
    search_max_retries: int = 3

    # Default boards / orgs the generic ATS sources will scan.
    greenhouse_boards: List[str] = [
        "greenhouse", "stripe", "cloudflare", "databricks", "airbnb",
        "discord", "lyft", "reddit", "quora", "wise",
    ]
    lever_companies: List[str] = [
        "lever", "netlify", "lookout", "patreon", "forward",
    ]
    ashby_orgs: List[str] = [
        "ashby", "ramp", "notion", "openai", "anthropic", "vercel", "linear",
    ]

settings = Settings()
