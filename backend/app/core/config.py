"""Application configuration for AI JobApply."""

from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = PROJECT_ROOT / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI JobApply"
    environment: str = "development"
    debug: bool = True

    # Database: SQLite by default for zero-config execution; swap to PostgreSQL via DATABASE_URL
    database_url: str = f"sqlite:///{DATA_DIR / 'ai_jobapply.db'}"

    # Security keys (override in production via .env)
    secret_key: str = "dev-change-me-in-production-ai-jobapply-jwt-secret-key-2026"
    encryption_key: str = ""  # Optional Fernet key; derived deterministically from secret_key if empty
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 days

    # CORS origins
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # File storage
    resumes_dir: Path = DATA_DIR / "resumes"
    excel_dir: Path = DATA_DIR / "excel"
    backups_dir: Path = DATA_DIR / "backups"
    excel_filename: str = "AI_JobApply_Tracker.xlsx"

    # Optional LLM enhancement (never exposed to frontend)
    openai_api_key: str = ""
    gemini_api_key: str = ""
    llm_model: str = "gpt-4o-mini"

    # Optional SMTP for email notifications
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""

    # Defaults
    default_daily_target: int = 50
    max_upload_mb: int = 10

    def ensure_dirs(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.resumes_dir.mkdir(parents=True, exist_ok=True)
        self.excel_dir.mkdir(parents=True, exist_ok=True)
        self.backups_dir.mkdir(parents=True, exist_ok=True)

    @property
    def excel_path(self) -> Path:
        return self.excel_dir / self.excel_filename

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings
