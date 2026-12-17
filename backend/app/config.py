"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
_PLACEHOLDER_KEYS = {
    "",
    "your_api_key_here",
    "your_gemini_api_key_here",
    "changeme",
    "replace_me",
}


class Settings(BaseSettings):
    """Runtime settings for KisanVoice AI."""

    model_config = SettingsConfigDict(
        env_file=(str(_ROOT_ENV_FILE), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    demo_mode: bool = False

    gemini_chat_model: str = "gemini-2.5-flash"
    gemini_fallback_chat_model: str = "gemini-2.0-flash"
    gemini_tertiary_chat_model: str = "gemini-3.6-flash"
    gemini_transcribe_model: str = "gemini-3.5-transcribe"
    gemini_tts_model: str = "gemini-3.8-flash-lite-tts"
    gemini_tts_voice: str = "Aoede"
    gemini_tts_voice_te: str = "te-in-advisor-1"
    gemini_tts_voice_en: str = "en-in-advisor-2"
    gemini_timeout_seconds: float = 6.0
    gemini_overall_timeout_seconds: float = 20.0
    gemini_max_output_tokens: int = 900

    router_url: str = "https://semantic-cache-router.onrender.com/ask"
    router_timeout_seconds: float = 1.0

    enable_gtts_demo_fallback: bool = True

    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    max_sessions: int = 200
    max_history_messages: int = 30
    sqlite_db_path: str = "kisanvoice.db"

    @property
    def is_gemini_enabled(self) -> bool:
        """Return True when a valid-looking Gemini API key is configured and demo mode is off."""
        cleaned_key = (self.gemini_api_key or "").strip()
        if not cleaned_key or cleaned_key.lower() in _PLACEHOLDER_KEYS:
            return False
        return not self.demo_mode

    @property
    def frontend_dir(self) -> Path:
        """Resolve the frontend static directory relative to the repo or container root."""
        candidates = [
            Path(__file__).resolve().parents[2] / "frontend",
            Path("/app/frontend"),
            Path(__file__).resolve().parents[2] / "static",
            Path("/app/static"),
        ]
        for candidate in candidates:
            if candidate.exists():
                return candidate
        return candidates[0]

    @property
    def crop_guides_path(self) -> Path:
        """Resolve verified_crop_guides.json relative to repo root or /app/data."""
        candidates = [
            Path(__file__).resolve().parents[2] / "data" / "verified_crop_guides.json",
            Path("/app/data/verified_crop_guides.json"),
        ]
        for candidate in candidates:
            if candidate.exists():
                return candidate
        return candidates[0]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


def create_gemini_client(settings: Settings):
    """Create a low-latency Gemini client with bounded timeout and single-attempt fail-fast."""
    from google import genai

    timeout_ms = max(2000, int(settings.gemini_timeout_seconds * 1000))
    return genai.Client(
        api_key=settings.gemini_api_key.strip(),
        http_options={
            "api_version": "v1beta",
            "timeout": timeout_ms,
            "retry_options": {"attempts": 1},
        },
    )
