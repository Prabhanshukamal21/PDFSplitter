
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    APP_NAME: str = "PDF Splitter"
    APP_VERSION: str = "1.0.0"

    STORAGE_DIR: Path = PROJECT_ROOT / "storage" / "jobs"

    MAX_UPLOAD_SIZE_MB: int = 500

    ALLOWED_ORIGINS: list[str] = [
        "http://localhost:5173",
    ]

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        extra="ignore",
    )


settings = Settings()
