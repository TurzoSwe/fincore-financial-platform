
from fastapi.testclient import TestClient

from app.main import app
from app.api.v1.endpoints import auth as auth_endpoint


async def fake_authenticate_user(*args, **kwargs):
    return None


def test_login_rate_limit_returns_429(monkeypatch):
    monkeypatch.setattr(
        auth_endpoint,
        "authenticate_user",
        fake_authenticate_user,
    )

    with TestClient(
        app,
        client=("198.51.100.77", 12345),
    ) as client:

        payload = {
            "email": "rate_limit_test@example.com",
            "password": "InvalidTestPassword123",
        }

        responses = [
            client.post("/api/v1/auth/login", json=payload)
            for _ in range(11)
        ]

    assert all(
        response.status_code == 401
        for response in responses[:10]
    )

    assert responses[10].status_code == 429
