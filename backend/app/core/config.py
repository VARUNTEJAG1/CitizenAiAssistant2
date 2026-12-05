from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from environment variables. No secrets live in code."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    database_url: str
    static_dir: str = "static"  # built web app, served by the API when this folder exists

    @field_validator("database_url")
    @classmethod
    def _driver(cls, v: str) -> str:
        """Hosts such as Render give postgres:// or postgresql://. This app uses the psycopg 3 driver."""
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60

    otp_ttl_seconds: int = 300
    otp_max_attempts: int = 5
    # When true, the OTP is returned in the API response and logged. This is a
    # SANDBOX_SIMULATED delivery channel for development only.
    otp_dev_echo: bool = False

    # password (default) or otp. In password mode the OTP endpoints are switched off.
    auth_mode: str = "password"
    seed_admin_email: str = "admin@example.gov"
    seed_admin_password: str | None = None  # if empty, the seed script generates one and prints it once
    max_login_attempts: int = 5
    lockout_minutes: int = 15
    # When false, missing documents are only a reminder at review time and never block a submission.
    require_documents: bool = False
    # Development or demo only: loads the invented sample documents (marked verified) when the knowledge base is empty.
    auto_load_samples: bool = False

    upload_dir: str = "./uploads"
    max_upload_mb: int = 10
    cors_origins: str = "http://localhost:5173"

    # RAG. Defaults run fully offline; set the Gemini values to use Gemini.
    embedding_provider: str = "hashing"  # hashing | gemini
    llm_provider: str = "extractive"  # extractive | gemini
    gemini_api_key: str | None = None
    gemini_embed_model: str = "gemini-embedding-001"
    gemini_chat_model: str = "gemini-2.5-flash"
    asr_provider: str = "none"  # none | gemini | whisper
    tts_provider: str = "none"  # none | gtts
    whisper_model: str = "small"
    max_audio_mb: int = 10
    webhook_secret: str | None = None  # required for the WhatsApp and IVR webhooks
    chroma_dir: str = "./chroma_data"
    rag_min_score: float = 0.25


@lru_cache
def get_settings() -> Settings:
    return Settings()
