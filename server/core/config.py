import sys
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Defines the application's configuration settings.

    Pydantic will automatically read from the environment or a .env file.
    """

    model_config = SettingsConfigDict(
        env_file=("env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    APP_BASE_URL: str = "http://localhost:8000"

    SONIOX_API_KEY: str

    ALIBABA_API_KEY: str = ""

    MAX_CACHE_MB: int = 10
    MAX_MEMORY_CACHE_MB: int = 128
    REDIS_URL: str | None = None
    REDIS_KEY_PREFIX: str = "calc-translation"
    RECEIVER_LEASE_TTL_SECONDS: int = 30
    RECEIVER_LEASE_HEARTBEAT_SECONDS: int = 10
    RECEIVER_LEASE_WAIT_SECONDS: int = 6

    DATABASE_URL: str | None = None
    DATA_DIR: Path = Path(__file__).resolve().parents[1] / "data"
    SQLITE_PATH: Path | None = None

    @field_validator("DATABASE_URL", "REDIS_URL", mode="before")
    @classmethod
    def _optional_backend_url(cls, value):
        if isinstance(value, str):
            value = value.strip()
            if value.lower() in {"", "null", "none"}:
                return None
        return value

    ENCRYPTION_KEY: str
    JWT_SECRET_KEY: str

    ZOOM_RTMS_ENABLED: str = "auto"
    BASE_SERVER_URL: str = "ws://127.0.0.1:8000/ws/transcribe"
    ZM_PRIVATE_KEY: str = ""
    ZM_PUBLIC_KEY: str = ""
    ZM_RTMS_CLIENT: str = ""
    ZM_RTMS_SECRET: str = ""
    ZM_RTMS_WEBHOOK_SECRET: str = ""
    ZM_WEBHOOK_SECRET: str = ""

    MAILER_TENANT_ID: str
    MAILER_CLIENT_ID: str
    MAILER_CLIENT_SECRET: str
    MAILER_SENDER_EMAIL: str

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_API_KEY: str = ""
    OLLAMA_MODEL: str = "llama3.1:8b"

    LOGGING_LEVEL: str = "INFO"


try:
    settings = Settings()

except Exception as e:
    print(f"FATAL: Failed to load application settings: {e}", file=sys.stderr)
    sys.exit("Failed to load configuration. Exiting.")
