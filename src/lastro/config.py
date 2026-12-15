from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://lastro:lastro@localhost:5432/lastro"
    redis_url: str = "redis://localhost:6379/0"
    erp_url: str = "http://localhost:8000/erp"
    company_cnpj: str = "18473629000114"
    company_name: str = "Grupo Andrade Distribuição S.A."
    secret_key: str
    upload_dir: Path = Path("data/uploads")
    max_upload_mb: int = 20
    session_hours: int = 8
    env: str = "local"
    web_dist: Path | None = None
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    llm_provider: Literal["gemini", "fake"] = "gemini"
    demo_gabarito: Path | None = None

    @property
    def is_local(self) -> bool:
        return self.env in {"local", "test"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
