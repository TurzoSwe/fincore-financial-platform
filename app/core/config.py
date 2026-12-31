from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    PROJECT_NAME: str = "FinCore"
    API_V1_PREFIX: str = "/api/v1"
    ENV: Literal["development", "staging", "production", "test"] = "development"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str = "fintech_db"
    DB_USER: str = "postgres"
    DB_PASSWORD: str | None = None
    DB_PASSWORD_FILE: str | None = None

    SECRET_KEY: str = ""
    SECRET_KEY_FILE: str | None = None

    # Redis and Celery
    REDIS_URL: str = "redis://127.0.0.1:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://127.0.0.1:6379/1"

    @model_validator(mode="after")
    def _validate_and_load_secrets(self) -> Self:
        self.DB_HOST = self.DB_HOST.strip()
        self.DB_NAME = self.DB_NAME.strip()
        self.DB_USER = self.DB_USER.strip()
        self.REDIS_URL = self.REDIS_URL.strip()
        self.CELERY_RESULT_BACKEND = self.CELERY_RESULT_BACKEND.strip()

        self.DB_PASSWORD = self._resolve_secret(
            "DB_PASSWORD",
            self.DB_PASSWORD,
            self.DB_PASSWORD_FILE,
        )

        secret_key = self._resolve_secret(
            "SECRET_KEY",
            self.SECRET_KEY,
            self.SECRET_KEY_FILE,
        )
        self.SECRET_KEY = secret_key if secret_key is not None else ""

        if len(self.SECRET_KEY) < 32:
            raise ValueError(
                "SECRET_KEY must be configured with at least 32 characters"
            )

        if self.ENV == "production" and not (
            self.DB_PASSWORD and self.DB_PASSWORD.strip()
        ):
            raise ValueError("DB_PASSWORD must be configured in production")

        return self

    def _resolve_secret(
        self,
        name: str,
        env_value: str | None,
        file_path: str | None,
    ) -> str | None:
        env_is_set = name in self.model_fields_set and env_value is not None
        file_is_set = (
            f"{name}_FILE" in self.model_fields_set
            and file_path is not None
            and bool(file_path.strip())
        )

        if env_is_set and file_is_set:
            raise ValueError(f"Configure only one of {name} or {name}_FILE")

        if file_is_set and file_path is not None:
            path = Path(file_path.strip())
            try:
                return path.read_text(encoding="utf-8").rstrip("\r\n")
            except OSError as exc:
                raise ValueError(
                    f"Unable to read secret file configured by {name}_FILE"
                ) from exc

        return env_value


settings = Settings()
