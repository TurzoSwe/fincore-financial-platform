
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.session import get_db
from app.api.v1.endpoints.auth import get_current_user
from app.services import wallet_service


class FakeDB:
    async def get(self, model, key):
        return None


@pytest.fixture
def client():
    user_id = uuid.uuid4()
    wallet_id = uuid.uuid4()

    user = SimpleNamespace(id=user_id)

    wallet = SimpleNamespace(
        id=wallet_id,
        user_id=user_id,
        currency="BDT",
        status="active",
        ledger_balance_minor=0,
        available_balance_minor=0,
        daily_limit_minor=1000000,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    async def fake_db():
        yield FakeDB()

    async def fake_user():
        return user

    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_current_user] = fake_user

    yield TestClient(app), wallet, user_id

    app.dependency_overrides.clear()


def test_create_wallet(client, monkeypatch):
    test_client, wallet, user_id = client

    async def fake_create(db, uid, data):
        return wallet

    monkeypatch.setattr(wallet_service, "create_wallet", fake_create)

    response = test_client.post(
        "/api/v1/wallets/",
        json={"currency": "BDT", "daily_limit_minor": 1000000},
    )

    assert response.status_code == 201
    assert response.json()["currency"] == "BDT"
    assert response.json()["user_id"] == str(user_id)


def test_list_wallets(client, monkeypatch):
    test_client, wallet, user_id = client

    async def fake_list(db, uid):
        return [wallet]

    monkeypatch.setattr(wallet_service, "get_user_wallets", fake_list)

    response = test_client.get("/api/v1/wallets/")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_get_wallet(client, monkeypatch):
    test_client, wallet, user_id = client

    async def fake_get(db, wallet_id, uid):
        return wallet

    monkeypatch.setattr(wallet_service, "get_wallet", fake_get)

    response = test_client.get(f"/api/v1/wallets/{wallet.id}")

    assert response.status_code == 200
    assert response.json()["id"] == str(wallet.id)


def test_freeze_wallet(client, monkeypatch):
    test_client, wallet, user_id = client

    async def fake_get(db, wallet_id, uid):
        return wallet

    async def fake_update(db, current_wallet, status):
        current_wallet.status = status
        return current_wallet

    monkeypatch.setattr(wallet_service, "get_wallet", fake_get)
    monkeypatch.setattr(wallet_service, "update_wallet_status", fake_update)

    response = test_client.patch(
        f"/api/v1/wallets/{wallet.id}/status",
        json={"status": "frozen"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "frozen"


def test_duplicate_wallet_returns_409(client, monkeypatch):
    test_client, wallet, user_id = client

    async def fake_create(db, uid, data):
        raise ValueError("A wallet for this currency already exists.")

    monkeypatch.setattr(wallet_service, "create_wallet", fake_create)

    response = test_client.post(
        "/api/v1/wallets/",
        json={"currency": "BDT", "daily_limit_minor": 1000000},
    )

    assert response.status_code == 409


def test_other_users_wallet_returns_404(client, monkeypatch):
    test_client, wallet, user_id = client

    async def fake_get(db, wallet_id, uid):
        return None

    monkeypatch.setattr(wallet_service, "get_wallet", fake_get)

    response = test_client.get(f"/api/v1/wallets/{wallet.id}")

    assert response.status_code == 404


def test_invalid_currency_is_rejected(client):
    test_client, wallet, user_id = client

    response = test_client.post(
        "/api/v1/wallets/",
        json={"currency": "XYZ", "daily_limit_minor": 1000000},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Unsupported currency code."


def test_zero_daily_limit_is_rejected(client):
    test_client, wallet, user_id = client

    response = test_client.post(
        "/api/v1/wallets/",
        json={"currency": "BDT", "daily_limit_minor": 0},
    )

    assert response.status_code == 422
