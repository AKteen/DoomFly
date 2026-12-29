import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Real environment variables (e.g. on Render) win over the local file.
load_dotenv(BACKEND_DIR / ".env", override=False)


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _origins() -> list[str]:
    raw = _env("CORS_ORIGINS", "http://localhost:5173")
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]


@dataclass(frozen=True)
class Settings:
    groq_api_key: str = field(default_factory=lambda: _env("GROQ_API_KEY"))
    database_url: str = field(default_factory=lambda: _env("DATABASE_URL"))
    cloudinary_cloud_name: str = field(default_factory=lambda: _env("CLOUDINARY_CLOUD_NAME"))
    cloudinary_api_key: str = field(default_factory=lambda: _env("CLOUDINARY_API_KEY"))
    cloudinary_api_secret: str = field(default_factory=lambda: _env("CLOUDINARY_API_SECRET"))
    cors_origins: list[str] = field(default_factory=_origins)
    max_upload_mb: int = field(default_factory=lambda: int(_env("MAX_UPLOAD_MB") or 50))
    max_video_seconds: float = field(default_factory=lambda: float(_env("MAX_VIDEO_SECONDS") or 60))
    frame_interval_sec: float = field(default_factory=lambda: float(_env("FRAME_INTERVAL_SEC") or 2))

    vision_model: str = "qwen/qwen3.8-27b"
    text_model: str = "openai/gpt-oss-120b"

    @property
    def cloudinary_enabled(self) -> bool:
        return bool(self.cloudinary_cloud_name and self.cloudinary_api_key and self.cloudinary_api_secret)


settings = Settings()
