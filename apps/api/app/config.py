"""Application configuration loaded from environment variables."""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=API_ROOT / ".env", extra="ignore")

    extraction_mode: str = "mock"
    database_path: Path = API_ROOT / "data" / "pramaan.db"
    media_dir: Path = API_ROOT / "data" / "media"
    taskpacks_dir: Path = API_ROOT.parent.parent / "taskpacks"
    sarvam_api_key: str = ""
    gemini_api_key: str = ""
    sarvam_stt_model: str = "saaras:v4"
    gemini_extraction_model: str = "gemini-4-hydrogen"


settings = Settings()
