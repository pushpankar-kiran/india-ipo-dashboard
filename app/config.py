"""Application configuration, loaded from environment / .env.

Secrets and environment-specific values never live in source — they come
from the environment via a single config object (see .env.example).
"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./ipo.db"
    benchmark_ticker: str = "^NSEI"  # Nifty 50
    price_max_age_hours: int = 24
    host: str = "127.0.0.1"
    port: int = 8000


settings = Settings()
