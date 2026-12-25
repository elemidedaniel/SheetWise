"""Application settings, read from environment variables (and a local .env file)."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR / ".env", BACKEND_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SheetWise"
    environment: str = "development"
    debug: bool = False

    # Database. SQLite works out of the box for local development; use PostgreSQL in production.
    database_url: str = f"sqlite:///{BACKEND_DIR / 'sheetwise.db'}"

    # Auth
    secret_key: str = Field(default="dev-only-change-me-please-0123456789abcdef", min_length=32)
    access_token_expire_minutes: int = 60 * 24
    jwt_algorithm: str = "HS256"

    # CORS: comma separated list of allowed origins
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # File handling
    upload_dir: Path = BACKEND_DIR / "storage" / "uploads"
    max_upload_mb: int = 25
    max_rows: int = 500_000
    max_columns: int = 300
    max_sheets: int = 20

    # AI provider
    ai_provider: str = "groq"
    groq_api_key: str | None = None
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "openai/gpt-oss-120b"
    # Only sent for models that accept it (Groq gpt-oss models). Leave blank to omit.
    groq_reasoning_effort: str | None = "low"
    ai_timeout_seconds: float = 30.0
    ai_max_retries: int = 2
    # Optional cost tracking, in USD per one million tokens. Leave at 0 to skip cost estimates.
    ai_input_cost_per_million: float = 0.0
    ai_output_cost_per_million: float = 0.0

    # Rate limits (requests per minute per user)
    rate_limit_ai_per_minute: int = 20
    rate_limit_upload_per_minute: int = 10

    @field_validator("groq_api_key", mode="before")
    @classmethod
    def _blank_key_is_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def ai_enabled(self) -> bool:
        return bool(self.groq_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
