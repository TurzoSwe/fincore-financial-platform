import json
import logging
from pathlib import Path

import jwt
import pytest
from pydantic import ValidationError
from starlette.requests import Request

from app.core import exceptions, security
from app.core import logging as app_logging
from app.core.config import Settings


def _clear_secret_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("DB_PASSWORD", "DB_PASSWORD_FILE", "SECRET_KEY", "SECRET_KEY_FILE"):
        monkeypatch.delenv(name, raising=False)


def test_settings_rejects_short_secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_secret_env(monkeypatch)
    with pytest.raises(ValidationError, match="at least 32 characters"):
        Settings(_env_file=None, SECRET_KEY="too-short")


def test_settings_loads_secrets_from_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _clear_secret_env(monkeypatch)
    secret_file = tmp_path / "secret_key.txt"
    db_file = tmp_path / "db_password.txt"
    secret_file.write_text("s" * 40 + "\r\n", encoding="utf-8")
    db_file.write_text("db-pass-123\n", encoding="utf-8")

    cfg = Settings(
        _env_file=None,
        SECRET_KEY_FILE=str(secret_file),
        DB_PASSWORD_FILE=str(db_file),
    )
    assert cfg.SECRET_KEY == "s" * 40
    assert cfg.DB_PASSWORD == "db-pass-123"


def test_settings_rejects_both_env_and_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _clear_secret_env(monkeypatch)
    secret_file = tmp_path / "secret_key.txt"
    secret_file.write_text("s" * 40, encoding="utf-8")

    with pytest.raises(ValidationError, match="Configure only one"):
        Settings(
            _env_file=None,
            SECRET_KEY="a" * 40,
            SECRET_KEY_FILE=str(secret_file),
        )


def test_settings_rejects_unreadable_secret_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _clear_secret_env(monkeypatch)
    missing = tmp_path / "does_not_exist.txt"

    with pytest.raises(ValidationError, match="Unable to read secret file"):
        Settings(_env_file=None, SECRET_KEY_FILE=str(missing))


def test_security_password_hash_and_verify() -> None:
    hashed = security.hash_password("StrongPass123!")
    assert hashed != "StrongPass123!"
    assert security.verify_password("StrongPass123!", hashed) is True
    assert security.verify_password("WrongPass!", hashed) is False


def test_security_access_token_roundtrip_and_invalid() -> None:
    token = security.create_access_token("user-123")
    payload = security.decode_access_token(token)
    assert payload["sub"] == "user-123"
    assert "exp" in payload
    assert "iat" in payload

    with pytest.raises(jwt.PyJWTError):
        security.decode_access_token(token + "tampered")


async def test_unexpected_exception_handler_hides_details(
    caplog: pytest.LogCaptureFixture,
) -> None:
    request = Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/boom",
            "headers": [],
            "query_string": b"",
        }
    )
    with caplog.at_level(logging.ERROR):
        response = await exceptions.unexpected_exception_handler(
            request, RuntimeError("internal-secret-boom")
        )

    assert response.status_code == 500
    body = json.loads(bytes(response.body).decode("utf-8"))
    assert body == {
        "error": "internal_server_error",
        "message": "An unexpected error occurred",
    }
    assert "internal-secret-boom" not in response.body.decode("utf-8")


def test_json_formatter_includes_exception() -> None:
    formatter = app_logging.JsonFormatter()
    try:
        raise RuntimeError("boom-trace")
    except RuntimeError as exc:
        record = logging.LogRecord(
            name="fincore.test",
            level=logging.ERROR,
            pathname=__file__,
            lineno=1,
            msg="failed",
            args=(),
            exc_info=(type(exc), exc, exc.__traceback__),
        )
    data = json.loads(formatter.format(record))
    assert data["level"] == "ERROR"
    assert data["message"] == "failed"
    assert "boom-trace" in data["exception"]


def test_setup_logging_rejects_invalid_level(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app_logging.settings, "LOG_LEVEL", "INVALID")
    with pytest.raises(ValueError, match="Invalid LOG_LEVEL"):
        app_logging.setup_logging()


def test_settings_requires_db_password_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_secret_env(monkeypatch)
    with pytest.raises(ValidationError, match="DB_PASSWORD must be configured"):
        Settings(_env_file=None, ENV="production", SECRET_KEY="a" * 40)

    cfg = Settings(
        _env_file=None,
        ENV="production",
        SECRET_KEY="a" * 40,
        DB_PASSWORD="strong-db-password",
    )
    assert cfg.DB_PASSWORD == "strong-db-password"
