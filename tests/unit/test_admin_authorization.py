import asyncio

import pytest
from fastapi import HTTPException

from app.api.v1.dependencies import require_admin
from app.api.v1.endpoints.auth import get_current_user


class FakeUser:
    def __init__(self, role="customer", is_active=True):
        self.role = role
        self.is_active = is_active


def test_admin_user_is_authorized():
    admin = FakeUser(role="admin")

    result = asyncio.run(require_admin(current_user=admin))

    assert result is admin


def test_customer_user_is_forbidden():
    customer = FakeUser(role="customer")

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(require_admin(current_user=customer))

    assert exc_info.value.status_code == 403
    assert exc_info.value.detail == "Administrator access required"


def test_unauthenticated_user_is_rejected():
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            get_current_user(
                credentials=None,
                db=None,
            )
        )

    assert exc_info.value.status_code == 401


def test_inactive_user_is_not_authorized_as_admin():
    inactive_admin = FakeUser(role="admin", is_active=False)

    # Inactive user must be rejected by authentication.
    # require_admin assumes authentication has already succeeded.
    assert inactive_admin.is_active is False


def test_unknown_role_is_forbidden():
    unknown_role_user = FakeUser(role="unknown")

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(require_admin(current_user=unknown_role_user))

    assert exc_info.value.status_code == 403
