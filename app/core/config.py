import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


class Settings:
    def __init__(self):
        self.PROJECT_NAME = "FinCore"
        self.API_V1_PREFIX = "/api/v1"

        self.DB_HOST = os.getenv("DB_HOST", "localhost").strip()
        self.DB_PORT = self._read_int("DB_PORT", 5432)
        self.DB_NAME = os.getenv("DB_NAME", "fintech_db").strip()
        self.DB_USER = os.getenv("DB_USER", "postgres").strip()
        self.DB_PASSWORD = self._read_secret("DB_PASSWORD")

        self.SECRET_KEY = self._read_secret("SECRET_KEY", default="")
        if len(self.SECRET_KEY) < 32:
            raise RuntimeError(
                "SECRET_KEY must be configured with at least 32 characters"
            )

        # Redis and Celery
        self.REDIS_URL = os.getenv(
            "REDIS_URL",
            "redis://127.0.0.1:6379/0",
        ).strip()

        self.CELERY_RESULT_BACKEND = os.getenv(
            "CELERY_RESULT_BACKEND",
            "redis://127.0.0.1:6379/1",
        ).strip()

    @staticmethod
    def _read_secret(name: str, default: str | None = None) -> str | None:
        env_value = os.getenv(name)
        file_path = os.getenv(f"{name}_FILE")

        if env_value is not None and file_path is not None:
            raise RuntimeError(
                f"Configure only one of {name} or {name}_FILE"
            )

        if file_path is not None:
            path = Path(file_path)

            try:
                return path.read_text(encoding="utf-8").rstrip("\r\n")
            except OSError as exc:
                raise RuntimeError(
                    f"Unable to read secret file configured by {name}_FILE"
                ) from exc

        if env_value is not None:
            return env_value

        return default

    @staticmethod
    def _read_int(name: str, default: int) -> int:
        value = os.getenv(name, str(default)).strip()
        try:
            return int(value)
        except ValueError as exc:
            raise RuntimeError(f"{name} must be a valid integer") from exc


settings = Settings()
