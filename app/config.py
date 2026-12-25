"""App settings, loaded from environment variables and the .env file (pydantic-settings)."""
from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    # --- Gemini ---
    # AI_API_KEY is the name used in .env; GEMINI_API_KEY also works.
    ai_api_key: str = Field(validation_alias=AliasChoices("AI_API_KEY", "GEMINI_API_KEY"))
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_ms: int = 60_000  # fail fast instead of retrying for minutes
    gemini_retry_attempts: int = 2

    # --- Database ---
    # e.g. mysql+pymysql://root:PASSWORD@127.0.0.1:3306/llm_demo
    database_url: str

    # --- Attachments ---
    max_upload_mb: int = 20  # total per question
    max_files: int = 5

    # --- App ---
    history_limit: int = 50  # chats shown in the sidebar
    port: int = 5050  # 5000 is used by another program on this PC
    debug: bool = Field(default=True, validation_alias=AliasChoices("APP_DEBUG", "FLASK_DEBUG"))

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Settings are read once per process and reused (FastAPI dependency)."""
    return Settings()
