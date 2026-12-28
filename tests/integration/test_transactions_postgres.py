
import pytest
from sqlalchemy import select

from app.models.ledger_entry import LedgerEntry
from app.models.wallet import Wallet
from app.services import transaction_service


async def get_wallet(db, wallet_id):
    result = await db.execute(
        select(Wallet)
        .where(Wallet.id == wallet_id)
        .execution_options(populate_existing=True)
    )
    return result.scalar_one()


async def get_entries(db, transaction_id):
    result = await db.execute(
        select(LedgerEntry).where(
            LedgerEntry.transaction_id == transaction_id
        )
    )
    return list(result.scalars().all())


def assert_balanced(entries, expected_amount):
    debits = sum(
        entry.amount_minor
        for entry in entries
        if entry.entry_type == "debit"
    )
    credits = sum(
        entry.amount_minor
        for entry in entries
        if entry.entry_type == "credit"
    )

    assert debits == credits == expected_amount
    assert len(entries) == 2


@pytest.mark.asyncio
async def test_postgres_deposit(db_context):
    db = db_context["db"]
    receiver = db_context["receiver"]

    receiver_id = receiver.id
    receiver_user_id = receiver.user_id

    transaction = await transaction_service.create_deposit(
        db=db,
        user_id=receiver_user_id,
        receiver_wallet_id=receiver_id,
        amount_minor=2500,
        description="PostgreSQL integration deposit",
    )

    updated_wallet = await get_wallet(db, receiver_id)

    assert updated_wallet.ledger_balance_minor == 4500
    assert updated_wallet.available_balance_minor == 4500

    assert transaction.transaction_type == "deposit"
    assert transaction.status == "completed"

    entries = await get_entries(db, transaction.id)
    assert_balanced(entries, 2500)

    assert any(
        entry.account_code == "EXTERNAL_CLEARING"
        and entry.entry_type == "debit"
        for entry in entries
    )

    assert any(
        entry.wallet_id == receiver_id
        and entry.entry_type == "credit"
        for entry in entries
    )


@pytest.mark.asyncio
async def test_postgres_withdrawal(db_context):
    db = db_context["db"]
    user_id = db_context["user"].id
    sender_id = db_context["sender"].id

    transaction = await transaction_service.create_withdrawal(
        db=db,
        user_id=user_id,
        sender_wallet_id=sender_id,
        amount_minor=3000,
        description="PostgreSQL integration withdrawal",
    )

    updated_wallet = await get_wallet(db, sender_id)

    assert updated_wallet.ledger_balance_minor == 7000
    assert updated_wallet.available_balance_minor == 7000

    assert transaction.transaction_type == "withdrawal"
    assert transaction.status == "completed"

    entries = await get_entries(db, transaction.id)
    assert_balanced(entries, 3000)

    assert any(
        entry.wallet_id == sender_id
        and entry.entry_type == "debit"
        for entry in entries
    )

    assert any(
        entry.account_code == "EXTERNAL_CLEARING"
        and entry.entry_type == "credit"
        for entry in entries
    )


@pytest.mark.asyncio
async def test_postgres_transfer(db_context):
    db = db_context["db"]
    user_id = db_context["user"].id
    sender_id = db_context["sender"].id
    receiver_id = db_context["receiver"].id

    transaction = await transaction_service.create_transfer(
        db=db,
        user_id=user_id,
        sender_wallet_id=sender_id,
        receiver_wallet_id=receiver_id,
        amount_minor=2000,
        description="PostgreSQL integration transfer",
    )

    updated_sender = await get_wallet(db, sender_id)
    updated_receiver = await get_wallet(db, receiver_id)

    assert updated_sender.ledger_balance_minor == 8000
    assert updated_sender.available_balance_minor == 8000

    assert updated_receiver.ledger_balance_minor == 4000
    assert updated_receiver.available_balance_minor == 4000

    assert transaction.transaction_type == "transfer"
    assert transaction.status == "completed"

    entries = await get_entries(db, transaction.id)
    assert_balanced(entries, 2000)

    assert any(
        entry.wallet_id == sender_id
        and entry.entry_type == "debit"
        for entry in entries
    )

    assert any(
        entry.wallet_id == receiver_id
        and entry.entry_type == "credit"
        for entry in entries
    )


@pytest.mark.asyncio
async def test_postgres_insufficient_balance_rolls_back(db_context):
    db = db_context["db"]
    user_id = db_context["user"].id
    sender_id = db_context["sender"].id

    with pytest.raises(ValueError, match="Insufficient wallet balance"):
        await transaction_service.create_withdrawal(
            db=db,
            user_id=user_id,
            sender_wallet_id=sender_id,
            amount_minor=50000,
        )

    updated_sender = await get_wallet(db, sender_id)

    assert updated_sender.ledger_balance_minor == 10000
    assert updated_sender.available_balance_minor == 10000
