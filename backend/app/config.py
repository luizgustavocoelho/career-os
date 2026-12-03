from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")
    environment: str = "development"
    database_url: str = "sqlite:///./data/careeros.db"
    app_origin: str = "http://localhost:3000"
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    cookie_secure: bool = False
    registration_enabled: bool = True
    registration_limit: int = 1
    session_days: int = 7
    openai_api_key: str = ""
    ai_model: str = "gpt-4.1-mini"
    ai_daily_limit: int = 30
    jooble_api_key: str = ""
    jooble_region: Literal["br", "us", "pt"] = "br"
    upload_max_mb: int = 8
    data_dir: Path = Path("data")
    # Encryption key for TOTP secrets and other sensitive data at rest (32 bytes base64)
    encryption_key: str = ""
    # Email configuration
    sendgrid_api_key: str = ""
    email_from: str = "noreply@careeros.com"
    # App name for TOTP issuer
    app_name: str = "CareerOS"
    # WebAuthn Relying Party ID (defaults to localhost for development)
    webauthn_rp_id: str = "localhost"

    @model_validator(mode="after")
    def absolute_local_paths(self):
        from sqlalchemy.engine import make_url

        if not self.data_dir.is_absolute():
            self.data_dir = (BACKEND_ROOT / self.data_dir).resolve()
        url = make_url(self.database_url)
        if url.get_backend_name() == "sqlite" and url.database not in (None, "", ":memory:"):
            path = Path(url.database)
            if not path.is_absolute():
                self.database_url = url.set(
                    database=str((BACKEND_ROOT / path).resolve())
                ).render_as_string(hide_password=False)
        return self

    def validate_production(self):
        if self.environment == "production":
            if not self.cookie_secure or not self.app_origin.startswith("https://"):
                raise RuntimeError("Production requires HTTPS and COOKIE_SECURE=true")
            if not self.database_url.startswith("postgresql"):
                raise RuntimeError("Production requires PostgreSQL")
            if not self.encryption_key:
                raise RuntimeError("Production requires ENCRYPTION_KEY (32 bytes base64)")
            if not self.sendgrid_api_key:
                raise RuntimeError("Production requires SENDGRID_API_KEY for transactional emails")
            if not self.email_from or not self.email_from.strip():
                raise RuntimeError("Production requires EMAIL_FROM address")
            # Validate encryption key format (base64 encoded 32 bytes = 44 chars)
            if len(self.encryption_key) != 44:
                raise RuntimeError("ENCRYPTION_KEY must be 32 bytes base64 encoded (44 characters)")


@lru_cache
def settings() -> Settings:
    return Settings()
