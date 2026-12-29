"""Application configuration loaded from environment variables."""

from pathlib import Path
from typing import Literal
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=API_ROOT / ".env", extra="ignore")

    extraction_mode: Literal["mock", "live"] = "mock"
    database_path: Path = API_ROOT / "data" / "pramaan.db"
    media_dir: Path = API_ROOT / "data" / "media"
    taskpacks_dir: Path = API_ROOT.parent.parent / "taskpacks"
    sarvam_api_key: str = ""
    gemini_api_key: str = ""
    sarvam_stt_model: str = "saaras:v4"
    gemini_extraction_model: str = "gemini-4-hydrogen"

    @field_validator("database_path", "media_dir", "taskpacks_dir", mode="after")
    @classmethod
    def _resolve_relative_to_api_root(cls, value: Path) -> Path:
        if value.is_absolute():
            return value
        return (API_ROOT / value).resolve()


settings = Settings()
