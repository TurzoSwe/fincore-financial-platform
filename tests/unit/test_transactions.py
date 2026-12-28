
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.session import get_db
from app.api.v1.endpoints.auth import get_current_user
from app.services import transaction_service


@pytest.fixture
def client():
    user_id = uuid.uuid4()
    sender_wallet_id = uuid.uuid4()
    receiver_wallet_id = uuid.uuid4()

    user = SimpleNamespace(id=user_id)

    transaction = SimpleNamespace(
        id=uuid.uuid4(),
        reference="FC-TEST123456",
        transaction_type="transfer",
        status="completed",
        amount_minor=5000,
        currency="BDT",
        sender_wallet_id=sender_wallet_id,
        receiver_wallet_id=receiver_wallet_id,
        description="Test transaction",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    class FakeDB:
        async def get(self, model, key):
            return None

    async def fake_db():
        yield FakeDB()

    async def fake_user():
        return user

    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_current_user] = fake_user

    yield (
        TestClient(app),
        user_id,
        sender_wallet_id,
        receiver_wallet_id,
        transaction,
    )

    app.dependency_overrides.clear()


def test_deposit_api(client, monkeypatch):
    test_client, user_id, sender_id, receiver_id, transaction = client

    async def fake_deposit(**kwargs):
        return transaction

    monkeypatch.setattr(
        transaction_service,
        "create_deposit",
        fake_deposit,
    )

    response = test_client.post(
        "/api/v1/transactions/deposit",
        json={
            "receiver_wallet_id": str(receiver_id),
            "amount_minor": 5000,
            "description": "Test deposit",
        },
    )

    assert response.status_code == 201
    assert response.json()["transaction_type"] == "transfer"
    assert response.json()["amount_minor"] == 5000


def test_withdrawal_api(client, monkeypatch):
    test_client, user_id, sender_id, receiver_id, transaction = client

    async def fake_withdrawal(**kwargs):
        return transaction

    monkeypatch.setattr(
        transaction_service,
        "create_withdrawal",
        fake_withdrawal,
    )

    response = test_client.post(
        "/api/v1/transactions/withdraw",
        json={
            "sender_wallet_id": str(sender_id),
            "amount_minor": 5000,
            "description": "Test withdrawal",
        },
    )

    assert response.status_code == 201
    assert response.json()["amount_minor"] == 5000


def test_transfer_api(client, monkeypatch):
    test_client, user_id, sender_id, receiver_id, transaction = client

    async def fake_transfer(**kwargs):
        return transaction

    monkeypatch.setattr(
        transaction_service,
        "create_transfer",
        fake_transfer,
    )

    response = test_client.post(
        "/api/v1/transactions/transfer",
        json={
            "sender_wallet_id": str(sender_id),
            "receiver_wallet_id": str(receiver_id),
            "amount_minor": 5000,
            "description": "Test transfer",
        },
    )

    assert response.status_code == 201
    assert response.json()["amount_minor"] == 5000


def test_deposit_rejects_zero_amount(client):
    test_client, user_id, sender_id, receiver_id, transaction = client

    response = test_client.post(
        "/api/v1/transactions/deposit",
        json={
            "receiver_wallet_id": str(receiver_id),
            "amount_minor": 0,
        },
    )

    assert response.status_code == 422


def test_withdrawal_rejects_negative_amount(client):
    test_client, user_id, sender_id, receiver_id, transaction = client

    response = test_client.post(
        "/api/v1/transactions/withdraw",
        json={
            "sender_wallet_id": str(sender_id),
            "amount_minor": -100,
        },
    )

    assert response.status_code == 422


def test_transfer_rejects_missing_receiver_wallet(client):
    test_client, user_id, sender_id, receiver_id, transaction = client

    response = test_client.post(
        "/api/v1/transactions/transfer",
        json={
            "sender_wallet_id": str(sender_id),
            "amount_minor": 5000,
        },
    )

    assert response.status_code == 422


def test_transfer_service_error_returns_400(client, monkeypatch):
    test_client, user_id, sender_id, receiver_id, transaction = client

    async def fake_transfer(**kwargs):
        raise ValueError("Insufficient wallet balance.")

    monkeypatch.setattr(
        transaction_service,
        "create_transfer",
        fake_transfer,
    )

    response = test_client.post(
        "/api/v1/transactions/transfer",
        json={
            "sender_wallet_id": str(sender_id),
            "receiver_wallet_id": str(receiver_id),
            "amount_minor": 5000,
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Insufficient wallet balance."




def test_deposit_api_passes_idempotency_key(client, monkeypatch):
    test_client, user_id, sender_id, receiver_id, transaction = client

    captured_kwargs = {}

    async def fake_deposit(**kwargs):
        captured_kwargs.update(kwargs)
        return transaction

    monkeypatch.setattr(
        transaction_service,
        "create_deposit",
        fake_deposit,
    )

    response = test_client.post(
        "/api/v1/transactions/deposit",
        headers={"Idempotency-Key": "deposit-test-key-001"},
        json={
            "receiver_wallet_id": str(receiver_id),
            "amount_minor": 5000,
            "description": "Test deposit",
        },
    )

    assert response.status_code == 201
    assert captured_kwargs["idempotency_key"] == "deposit-test-key-001"


def test_deposit_api_returns_409_for_idempotency_conflict(
    client,
    monkeypatch,
):
    test_client, user_id, sender_id, receiver_id, transaction = client

    async def fake_deposit(**kwargs):
        raise transaction_service.IdempotencyConflictError(
            "Idempotency key was already used with a different request."
        )

    monkeypatch.setattr(
        transaction_service,
        "create_deposit",
        fake_deposit,
    )

    response = test_client.post(
        "/api/v1/transactions/deposit",
        headers={"Idempotency-Key": "deposit-conflict-key"},
        json={
            "receiver_wallet_id": str(receiver_id),
            "amount_minor": 5000,
            "description": "Test deposit",
        },
    )

    assert response.status_code == 409
    assert "Idempotency" in response.json()["detail"]


def test_deposit_api_rejects_idempotency_key_over_128_characters(client):
    test_client, user_id, sender_id, receiver_id, transaction = client

    response = test_client.post(
        "/api/v1/transactions/deposit",
        headers={"Idempotency-Key": "a" * 129},
        json={
            "receiver_wallet_id": str(receiver_id),
            "amount_minor": 5000,
            "description": "Test deposit",
        },
    )

    assert response.status_code == 400