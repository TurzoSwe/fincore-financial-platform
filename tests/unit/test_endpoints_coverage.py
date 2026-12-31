import uuid
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials
from starlette.requests import Request

from app.api.v1.endpoints import auth, notification, transactions, users, wallets


def _make_request(method: str, path: str) -> Request:
    return Request(
        {
            "type": "http",
            "method": method,
            "path": path,
            "headers": [],
            "query_string": b"",
            "client": ("127.0.0.1", 12345),
        }
    )


def _make_db_with_scalar(value: Any) -> Any:
    result = SimpleNamespace(scalar_one_or_none=lambda: value)
    return SimpleNamespace(execute=AsyncMock(return_value=result), get=AsyncMock())


async def test_get_current_user_missing_subject(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(auth, "decode_access_token", lambda token: {})
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="tok")
    with pytest.raises(HTTPException) as exc_info:
        await auth.get_current_user(credentials=creds, db=_make_db_with_scalar(None))
    assert exc_info.value.status_code == 401


async def test_get_current_user_success_and_inactive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id = uuid.uuid4()
    active_user = SimpleNamespace(id=user_id, is_active=True)
    inactive_user = SimpleNamespace(id=user_id, is_active=False)
    monkeypatch.setattr(
        auth, "decode_access_token", lambda token: {"sub": str(user_id)}
    )
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="tok")

    found = await auth.get_current_user(
        credentials=creds, db=_make_db_with_scalar(active_user)
    )
    assert found is active_user

    with pytest.raises(HTTPException) as exc_info:
        await auth.get_current_user(
            credentials=creds, db=_make_db_with_scalar(inactive_user)
        )
    assert exc_info.value.status_code == 401


async def test_auth_register_login_and_me(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth.limiter, "enabled", False)
    user = SimpleNamespace(id=uuid.uuid4(), is_active=True, role="customer")
    req = _make_request("POST", "/api/v1/auth/register")

    monkeypatch.setattr(auth, "register_user", AsyncMock(return_value=user))
    assert (
        await auth.register(
            request=req,
            response=Response(),
            data=cast(Any, SimpleNamespace(email="a@b.com", password="pw")),
            db=cast(Any, object()),
        )
        is user
    )

    monkeypatch.setattr(
        auth, "register_user", AsyncMock(side_effect=ValueError("Email exists"))
    )
    with pytest.raises(HTTPException) as exc_info:
        await auth.register(
            request=req,
            response=Response(),
            data=cast(Any, SimpleNamespace(email="a@b.com", password="pw")),
            db=cast(Any, object()),
        )
    assert exc_info.value.status_code == 409

    monkeypatch.setattr(auth, "authenticate_user", AsyncMock(return_value=user))
    monkeypatch.setattr(auth, "create_access_token", lambda sub: f"token-for-{sub}")
    token_resp = await auth.login(
        request=_make_request("POST", "/api/v1/auth/login"),
        response=Response(),
        data=cast(Any, SimpleNamespace(email="a@b.com", password="pw")),
        db=cast(Any, object()),
    )
    assert token_resp.access_token == f"token-for-{user.id}"
    assert await auth.get_me(current_user=cast(Any, user)) is user


async def test_users_endpoints_access_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    me_id = uuid.uuid4()
    other_id = uuid.uuid4()
    current_user = cast(Any, SimpleNamespace(id=me_id))
    updated_user = SimpleNamespace(id=me_id, full_name="Updated")
    update_mock = AsyncMock(return_value=updated_user)
    delete_mock = AsyncMock(return_value=None)
    monkeypatch.setattr(users.user_service, "update_user", update_mock)
    monkeypatch.setattr(users.user_service, "delete_user", delete_mock)

    with pytest.raises(HTTPException) as exc_info:
        await users.create_user(
            user=cast(Any, SimpleNamespace()),
            db=cast(Any, object()),
            current_user=current_user,
        )
    assert exc_info.value.status_code == 403

    assert await users.get_users(limit=10, current_user=current_user) == [current_user]
    assert (
        await users.get_user(user_id=me_id, current_user=current_user) is current_user
    )

    with pytest.raises(HTTPException) as exc_info:
        await users.get_user(user_id=other_id, current_user=current_user)
    assert exc_info.value.status_code == 404

    with pytest.raises(HTTPException) as exc_info:
        await users.update_user(
            user_id=other_id,
            user_update=cast(Any, SimpleNamespace()),
            db=cast(Any, object()),
            current_user=current_user,
        )
    assert exc_info.value.status_code == 404

    assert (
        await users.update_user(
            user_id=me_id,
            user_update=cast(Any, SimpleNamespace()),
            db=cast(Any, object()),
            current_user=current_user,
        )
        is updated_user
    )

    with pytest.raises(HTTPException) as exc_info:
        await users.delete_user(
            user_id=other_id, db=cast(Any, object()), current_user=current_user
        )
    assert exc_info.value.status_code == 404

    await users.delete_user(
        user_id=me_id, db=cast(Any, object()), current_user=current_user
    )
    delete_mock.assert_awaited_once()


async def test_wallet_status_admin_and_not_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wallet_id = uuid.uuid4()
    customer = cast(Any, SimpleNamespace(id=uuid.uuid4(), role="customer"))
    admin = cast(Any, SimpleNamespace(id=uuid.uuid4(), role="admin"))
    wallet_obj = SimpleNamespace(id=wallet_id, status="frozen")
    db = SimpleNamespace(get=AsyncMock(return_value=wallet_obj))

    with pytest.raises(HTTPException) as exc_info:
        await wallets.change_wallet_status(
            wallet_id=wallet_id,
            data=cast(Any, SimpleNamespace(status="active")),
            db=cast(Any, db),
            current_user=customer,
        )
    assert exc_info.value.status_code == 403

    monkeypatch.setattr(
        wallets.wallet_service,
        "update_wallet_status",
        AsyncMock(return_value=wallet_obj),
    )
    result = await wallets.change_wallet_status(
        wallet_id=wallet_id,
        data=cast(Any, SimpleNamespace(status="active")),
        db=cast(Any, db),
        current_user=admin,
    )
    assert result is wallet_obj
    db.get.assert_awaited_once()

    db_missing = SimpleNamespace(get=AsyncMock(return_value=None))
    with pytest.raises(HTTPException) as exc_info:
        await wallets.change_wallet_status(
            wallet_id=wallet_id,
            data=cast(Any, SimpleNamespace(status="frozen")),
            db=cast(Any, db_missing),
            current_user=admin,
        )
    assert exc_info.value.status_code == 404


async def test_notifications_endpoints(monkeypatch: pytest.MonkeyPatch) -> None:
    user = cast(Any, SimpleNamespace(id=uuid.uuid4()))
    notif_id = uuid.uuid4()
    notif = SimpleNamespace(id=notif_id)

    monkeypatch.setattr(
        notification.notification_service,
        "get_user_notifications",
        AsyncMock(return_value=[notif]),
    )
    assert await notification.list_notifications(
        limit=10, offset=0, db=cast(Any, object()), current_user=user
    ) == [notif]

    monkeypatch.setattr(
        notification.notification_service,
        "mark_notification_as_read",
        AsyncMock(return_value=notif),
    )
    assert (
        await notification.mark_notification_read(
            notification_id=notif_id, db=cast(Any, object()), current_user=user
        )
        is notif
    )

    monkeypatch.setattr(
        notification.notification_service,
        "mark_notification_as_read",
        AsyncMock(return_value=None),
    )
    with pytest.raises(HTTPException) as exc_info:
        await notification.mark_notification_read(
            notification_id=notif_id, db=cast(Any, object()), current_user=user
        )
    assert exc_info.value.status_code == 404


async def test_transactions_withdraw_error_and_reverse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = cast(Any, SimpleNamespace(id=uuid.uuid4()))
    tx_id = uuid.uuid4()
    data = cast(
        Any,
        SimpleNamespace(
            sender_wallet_id=uuid.uuid4(),
            amount_minor=100,
            description="withdraw",
        ),
    )

    monkeypatch.setattr(
        transactions.transaction_service,
        "create_withdrawal",
        AsyncMock(
            side_effect=transactions.transaction_service.WalletNotFoundError(
                "Wallet missing"
            )
        ),
    )
    with pytest.raises(HTTPException) as exc_info:
        await transactions.withdraw(
            data=data,
            db=cast(Any, object()),
            current_user=user,
            idempotency_key="valid-key",
        )
    assert exc_info.value.status_code == 404

    rev_data = cast(Any, SimpleNamespace(reason="duplicate charge"))
    reversed_tx = SimpleNamespace(id=tx_id)
    monkeypatch.setattr(
        transactions.reversal_service,
        "reverse_transaction",
        AsyncMock(return_value=reversed_tx),
    )
    assert (
        await transactions.reverse_transaction(
            transaction_id=tx_id,
            data=rev_data,
            db=cast(Any, object()),
            current_admin=user,
        )
        is reversed_tx
    )

    for exc, expected_code in (
        (transactions.reversal_service.TransactionNotFoundError("not found"), 404),
        (transactions.reversal_service.ReversalConflictError("already reversed"), 409),
        (ValueError("bad request"), 400),
    ):
        monkeypatch.setattr(
            transactions.reversal_service,
            "reverse_transaction",
            AsyncMock(side_effect=exc),
        )
        with pytest.raises(HTTPException) as exc_info:
            await transactions.reverse_transaction(
                transaction_id=tx_id,
                data=rev_data,
                db=cast(Any, object()),
                current_admin=user,
            )
        assert exc_info.value.status_code == expected_code


def test_idempotency_header_rejects_whitespace_only() -> None:
    with pytest.raises(HTTPException) as exc_info:
        transactions._validate_idempotency_header("   ")
    assert exc_info.value.status_code == 400
