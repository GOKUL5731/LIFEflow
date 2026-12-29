from pathlib import Path

from pydantic_settings import BaseSettings
from pydantic import model_validator


class Settings(BaseSettings):
    environment: str = "development"
    app_name: str = "LIFEflow AI"
    database_url: str = "sqlite:///./lifeflow.db"
    storage_root: Path = Path("./storage")
    jwt_secret: str = "dev-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    processing_version: str = "v1-foundation"
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://127.0.0.1:8000/api/integrations/google/callback"
    google_drive_scope: str = "https://www.googleapis.com/auth/drive"
    encryption_key_file: Path = Path("./storage/keys/vault.key")

    @model_validator(mode="after")
    def reject_default_production_secret(self):
        if self.environment.strip().lower() in {"prod", "production", "staging"}:
            if len(self.jwt_secret.strip()) < 32:
                raise ValueError("Set a JWT_SECRET of at least 32 characters")
        return self


settings = Settings()
