from functools import lru_cache
from pathlib import Path

from arq.connections import RedisSettings
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables and backend/.env."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_debug: bool = False
    database_url: str = "postgresql+asyncpg://syllabum:syllabum_dev@localhost:5433/syllabum"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: str = "http://localhost:5173"
    session_cookie_name: str = "syllabum_session"
    session_ttl_seconds: int = 604800
    auth_rate_limit_max_attempts: int = 5
    auth_rate_limit_window_seconds: int = 60
    job_lock_ttl_seconds: int = 600
    arq_job_timeout_seconds: int = 300
    ai_engine_step_delay_seconds: float = 0.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def cookie_secure(self) -> bool:
        return self.app_env.lower() not in {"development", "test", "local"}

    @property
    def arq_redis_settings(self) -> RedisSettings:
        return RedisSettings.from_dsn(self.redis_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
