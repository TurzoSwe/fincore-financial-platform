
import pytest

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import func, select

from app.api.v1.endpoints.auth import get_current_user
from app.core.security import create_access_token, hash_password
from app.models.ledger_entry import LedgerEntry
from app.models.user import User
from app.models.wallet import Wallet
from app.repositories.user_repository import delete_user
from app.services.auth_service import authenticate_user


@pytest.mark.asyncio
async def test_user_deactivation_preserves_financial_history_and_revokes_access(
    db_context,
):
    db = db_context["db"]
    user = db_context["user"]
    wallet = db_context["sender"]

    # Give the test user valid login credentials.
    user.password_hash = hash_password("TestPassword123!")
    await db.commit()

    # Create an access token before deactivation.
    old_token = create_access_token(str(user.id))

    # Record the existing ledger entry count.
    ledger_count_before = await db.scalar(
        select(func.count(LedgerEntry.id)).where(
            LedgerEntry.wallet_id == wallet.id
        )
    )

    assert ledger_count_before > 0

    # Deactivate the user.
    deactivated_user = await delete_user(db, user.id)

    assert deactivated_user is not None
    assert deactivated_user.is_active is False

    # Confirm the user record still exists.
    stored_user = await db.get(User, user.id)

    assert stored_user is not None
    assert stored_user.is_active is False

    # Confirm the wallet still exists.
    stored_wallet = await db.get(Wallet, wallet.id)

    assert stored_wallet is not None
    assert stored_wallet.user_id == user.id

    # Confirm ledger history is unchanged.
    ledger_count_after = await db.scalar(
        select(func.count(LedgerEntry.id)).where(
            LedgerEntry.wallet_id == wallet.id
        )
    )

    assert ledger_count_after == ledger_count_before

    # Confirm the deactivated user cannot log in.
    login_result = await authenticate_user(
        db,
        user.email,
        "TestPassword123!",
    )

    assert login_result is None

    # Confirm an existing JWT is rejected.
    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=old_token,
    )

    with pytest.raises(HTTPException) as error:
        await get_current_user(
            credentials=credentials,
            db=db,
        )

    assert error.value.status_code == 401
