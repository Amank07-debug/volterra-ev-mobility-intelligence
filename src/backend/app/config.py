"""Runtime configuration from environment variables (see .env.example / docs/DEPLOYMENT.md)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(REPO_ROOT / ".env", ".env"), extra="ignore")

    database_url: str = "postgresql://postgres:postgres@localhost:5432/volterra"
    # Comma-separated list of allowed CORS origins
    frontend_url: str = "http://localhost:3000"
    # If set (and not the placeholder), every /v1 endpoint except /v1/health requires
    # "Authorization: Bearer <token>". Leave empty for local development.
    api_token_secret: str = ""
    ml_model_dir: str = str(REPO_ROOT / "models")
    powerbi_report_url: str = ""
    log_level: str = "INFO"
    cache_ttl_seconds: int = 300
    # AI Analyst: optional LLM for question interpretation (answers stay grounded in SQL results)
    anthropic_api_key: str = ""
    ai_analyst_model: str = "claude-opus-5-6"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_url.split(",") if o.strip()]

    @property
    def auth_enabled(self) -> bool:
        return bool(self.api_token_secret) and self.api_token_secret != "changeme"


@lru_cache
def get_settings() -> Settings:
    return Settings()
