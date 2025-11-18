from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    api_key: str = Field(..., alias="API_KEY")
    provider_token: str = Field(..., alias="PROVIDER_TOKEN")
    database_url: str = Field(
        "sqlite+aiosqlite:///./media_jobs.db",
        alias="DATABASE_URL",
        description="SQLAlchemy async database URL",
    )
    log_level: str = Field("INFO", alias="LOG_LEVEL")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""

    return Settings()

