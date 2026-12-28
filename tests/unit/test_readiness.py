from fastapi.testclient import TestClient

import app.main as main


class FakeConnection:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def execute(self, statement):
        return None


class FailingConnection:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def execute(self, statement):
        raise RuntimeError("Database unavailable")


class FakeEngine:
    def __init__(self, connection):
        self.connection = connection

    def connect(self):
        return self.connection


def test_readiness_returns_200_when_database_is_available(monkeypatch):
    monkeypatch.setattr(
        main,
        "engine",
        FakeEngine(FakeConnection()),
    )

    client = TestClient(main.app)
    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "database": "connected",
    }


def test_readiness_returns_503_when_database_is_unavailable(monkeypatch):
    monkeypatch.setattr(
        main,
        "engine",
        FakeEngine(FailingConnection()),
    )

    client = TestClient(main.app)
    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {
        "detail": {
            "status": "not_ready",
            "database": "unavailable",
        }
    }
