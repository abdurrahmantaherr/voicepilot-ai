"""Typed application settings, loaded from environment variables and `.env`.

Every variable uses the `VP_` prefix (e.g. `VP_POSTGRES_HOST`). Secrets are `SecretStr`,
so they print as `**********` and must be unwrapped explicitly with `.get_secret_value()`.
"""

from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="VP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # `.env` also holds Docker/Compose variables we don't use here
    )

    env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # Defaults match the local Docker Compose stack (ports bound to 127.0.0.1).
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    postgres_user: str
    postgres_password: SecretStr
    postgres_db: str

    redis_host: str = "127.0.0.1"
    redis_port: int = 6379
    redis_password: SecretStr

    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_api_key: SecretStr

    # Per-dependency time limit for /readyz checks.
    readiness_timeout_seconds: float = 2.0
