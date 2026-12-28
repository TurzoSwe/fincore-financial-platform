
import asyncio

import pytest
from sqlalchemy import func, select

from app.models.financial_transaction import FinancialTransaction
from app.models.ledger_entry import LedgerEntry
from app.models.wallet import Wallet
from app.services import transaction_service


pytestmark = pytest.mark.asyncio


async def get_wallet(db, wallet_id):
    return await db.get(Wallet, wallet_id)


async def count_transactions(db, user_id, key):
    result = await db.execute(
        select(func.count(FinancialTransaction.id)).where(
            FinancialTransaction.idempotency_owner_id == user_id,
            FinancialTransaction.idempotency_key == key,
        )
    )
    return result.scalar_one()


async def count_ledger_entries(db, transaction_id):
    result = await db.execute(
        select(func.count(LedgerEntry.id)).where(
            LedgerEntry.transaction_id == transaction_id
        )
    )
    return result.scalar_one()


async def test_same_key_same_request_creates_only_one_deposit(db_context):
    db = db_context["db"]
    user = db_context["user"]
    wallet = db_context["sender"]

    user_id = user.id
    wallet_id = wallet.id
    original_balance = wallet.available_balance_minor

    key = "test-deposit-same-request"

    first = await transaction_service.create_deposit(
        db=db,
        user_id=user_id,
        receiver_wallet_id=wallet_id,
        amount_minor=1000,
        description="Idempotency deposit",
        idempotency_key=key,
    )

    second = await transaction_service.create_deposit(
        db=db,
        user_id=user_id,
        receiver_wallet_id=wallet_id,
        amount_minor=1000,
        description="Idempotency deposit",
        idempotency_key=key,
    )

    assert first.id == second.id

    await db.refresh(wallet)

    assert wallet.available_balance_minor == original_balance + 1000

    assert await count_transactions(db, user_id, key) == 1

    assert await count_ledger_entries(db, first.id) == 2


async def test_same_key_different_request_returns_conflict(db_context):
    db = db_context["db"]
    user = db_context["user"]
    wallet = db_context["sender"]

    # Save IDs before a possible rollback expires ORM objects.
    user_id = user.id
    wallet_id = wallet.id
    original_balance = wallet.available_balance_minor

    key = "test-deposit-different-request"

    first = await transaction_service.create_deposit(
        db=db,
        user_id=user_id,
        receiver_wallet_id=wallet_id,
        amount_minor=1000,
        description="First request",
        idempotency_key=key,
    )

    first_transaction_id = first.id
    first_amount = first.amount_minor

    with pytest.raises(
        transaction_service.IdempotencyConflictError
    ):
        await transaction_service.create_deposit(
            db=db,
            user_id=user_id,
            receiver_wallet_id=wallet_id,
            amount_minor=2000,
            description="Different request",
            idempotency_key=key,
        )

    await db.refresh(wallet)

    assert wallet.available_balance_minor == original_balance + 1000

    assert await count_transactions(db, user_id, key) == 1

    assert first_amount == 1000
    assert first_transaction_id is not None


async def test_concurrent_same_key_creates_only_one_transaction(db_context):
    user = db_context["user"]
    wallet = db_context["sender"]
    session_factory = db_context["session_factory"]

    user_id = user.id
    wallet_id = wallet.id
    original_balance = wallet.available_balance_minor

    key = "test-concurrent-same-key"

    async def make_request():
        async with session_factory() as db:
            return await transaction_service.create_deposit(
                db=db,
                user_id=user_id,
                receiver_wallet_id=wallet_id,
                amount_minor=1500,
                description="Concurrent idempotency deposit",
                idempotency_key=key,
            )

    first, second = await asyncio.gather(
        make_request(),
        make_request(),
    )

    assert first.id == second.id

    async with session_factory() as db:
        refreshed_wallet = await get_wallet(db, wallet_id)

        assert (
            refreshed_wallet.available_balance_minor
            == original_balance + 1500
        )

        assert await count_transactions(db, user_id, key) == 1

        assert await count_ledger_entries(db, first.id) == 2


async def test_different_users_can_use_same_idempotency_key(db_context):
    db = db_context["db"]

    first_user = db_context["user"]
    first_wallet = db_context["sender"]
    second_wallet = db_context["receiver"]

    # Save IDs before creating transactions.
    first_user_id = first_user.id
    first_wallet_id = first_wallet.id
    second_user_id = second_wallet.user_id
    second_wallet_id = second_wallet.id

    key = "test-different-users-same-key"

    first = await transaction_service.create_deposit(
        db=db,
        user_id=first_user_id,
        receiver_wallet_id=first_wallet_id,
        amount_minor=1000,
        description="First user's deposit",
        idempotency_key=key,
    )

    second = await transaction_service.create_deposit(
        db=db,
        user_id=second_user_id,
        receiver_wallet_id=second_wallet_id,
        amount_minor=2000,
        description="Second user's deposit",
        idempotency_key=key,
    )

    assert first.id != second.id

    assert first.idempotency_owner_id == first_user_id
    assert second.idempotency_owner_id == second_user_id

    assert await count_transactions(db, first_user_id, key) == 1
    assert await count_transactions(db, second_user_id, key) == 1
