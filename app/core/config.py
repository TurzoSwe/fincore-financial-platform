
import os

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
        self.DB_PASSWORD = os.getenv("DB_PASSWORD")

        self.SECRET_KEY = os.getenv("SECRET_KEY", "")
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
    def _read_int(name: str, default: int) -> int:
        value = os.getenv(name, str(default)).strip()
        try:
            return int(value)
        except ValueError as exc:
            raise RuntimeError(f"{name} must be a valid integer") from exc


settings = Settings()
