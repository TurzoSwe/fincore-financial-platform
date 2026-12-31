import uuid
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.tasks import health_tasks, notification_tasks


class _FakeSessionContext:
    def __init__(self, db: SimpleNamespace) -> None:
        self._db = db

    async def __aenter__(self) -> SimpleNamespace:
        return self._db

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        return False


def _patch_async_db(
    monkeypatch: pytest.MonkeyPatch, notification: SimpleNamespace | None
) -> tuple[SimpleNamespace, SimpleNamespace]:
    engine = SimpleNamespace(dispose=AsyncMock())
    result = SimpleNamespace(scalar_one_or_none=lambda: notification)
    db = SimpleNamespace(
        execute=AsyncMock(return_value=result),
        commit=AsyncMock(),
    )
    monkeypatch.setattr(
        notification_tasks, "create_async_engine", lambda *args, **kwargs: engine
    )
    monkeypatch.setattr(
        notification_tasks,
        "async_sessionmaker",
        lambda *args, **kwargs: lambda: _FakeSessionContext(db),
    )
    return engine, db


def test_health_ping_task() -> None:
    payload = health_tasks.ping()
    assert payload["status"] == "success"
    assert "FinCore background worker" in payload["message"]
    datetime.fromisoformat(payload["timestamp"])


async def test_process_notification_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    engine, db = _patch_async_db(monkeypatch, None)
    status = await notification_tasks._process_notification(uuid.uuid4())
    assert status == "not_found"
    db.commit.assert_not_awaited()
    engine.dispose.assert_awaited_once()


async def test_process_notification_already_processed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    notif = SimpleNamespace(delivery_status="processed")
    engine, db = _patch_async_db(monkeypatch, notif)
    status = await notification_tasks._process_notification(uuid.uuid4())
    assert status == "processed"
    db.commit.assert_not_awaited()
    engine.dispose.assert_awaited_once()


async def test_process_notification_marks_processed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    notif = SimpleNamespace(delivery_status="pending")
    engine, db = _patch_async_db(monkeypatch, notif)
    status = await notification_tasks._process_notification(uuid.uuid4())
    assert status == "processed"
    assert notif.delivery_status == "processed"
    db.commit.assert_awaited_once()
    engine.dispose.assert_awaited_once()


def test_process_notification_task_success(monkeypatch: pytest.MonkeyPatch) -> None:
    nid = str(uuid.uuid4())
    monkeypatch.setattr(
        notification_tasks, "_process_notification", AsyncMock(return_value="processed")
    )
    result = notification_tasks.process_notification.run(nid)
    assert result == {"status": "processed", "notification_id": nid}


def test_process_notification_task_invalid_uuid_does_not_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    retry_mock = MagicMock()
    monkeypatch.setattr(notification_tasks.process_notification, "retry", retry_mock)
    with pytest.raises(ValueError):
        notification_tasks.process_notification.run("not-a-uuid")
    retry_mock.assert_not_called()


def test_process_notification_task_retries_on_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    retry_mock = MagicMock(side_effect=RuntimeError("retry-triggered"))
    monkeypatch.setattr(notification_tasks.process_notification, "retry", retry_mock)
    monkeypatch.setattr(
        notification_tasks,
        "_process_notification",
        AsyncMock(side_effect=RuntimeError("db down")),
    )
    with pytest.raises(RuntimeError, match="retry-triggered"):
        notification_tasks.process_notification.run(str(uuid.uuid4()))
    retry_mock.assert_called_once()
