"""Central configuration, loaded from environment variables / backend/.env."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]

# Image formats we accept (detected from the file content, not the file name).
ALLOWED_IMAGE_FORMATS: dict[str, tuple[str, str]] = {
    # Pillow format -> (mime type, extension)
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "WEBP": ("image/webp", ".webp"),
}
ALLOWED_MIME_TYPES = [mime for mime, _ in ALLOWED_IMAGE_FORMATS.values()]
MAX_IMAGE_PIXELS = 50_000_000  # decompression-bomb guard


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "CampusLens API"
    app_version: str = "0.1.0"
    app_env: str = "development"
    debug: bool = False

    database_url: str = "sqlite:///./data/campuslens.db"
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = 10
    max_files_per_request: int = 8

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # --- Google Gemini (server-side only; the key never reaches the browser) ---
    gemini_api_key: str = ""
    # Verified against the official Gemini API model page on 2026-12-07
    # (stable, image + text input, structured outputs). Change via GEMINI_MODEL.
    gemini_model: str = "gemini-3.8-flash"
    # "interactions" = Google's current recommended API (default since June 2026).
    # "generate_content" = the older, still fully supported API (fallback switch).
    gemini_api_mode: str = "interactions"
    gemini_timeout_seconds: float = 60.0
    gemini_max_output_tokens: int = 8192  # thinking tokens count against this budget
    # low | medium | high. ("minimal" is rejected by gemini-3.8-flash.) Empty = model default.
    gemini_thinking_level: str = "low"
    gemini_max_retries: int = 1  # extra attempts for transient errors (429/5xx/timeouts)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    @property
    def resolved_database_url(self) -> str:
        """Make relative SQLite paths relative to the backend folder, not the cwd."""
        prefix = "sqlite:///"
        url = self.database_url
        if url.startswith(prefix) and not url.startswith("sqlite:////") and ":memory:" not in url:
            rel = url[len(prefix):]
            if not Path(rel).is_absolute():
                return f"{prefix}{(BACKEND_DIR / rel).resolve().as_posix()}"
        return url

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def gemini_key(self) -> str:
        return self.gemini_api_key.strip()


@lru_cache
def get_settings() -> Settings:
    return Settings()
