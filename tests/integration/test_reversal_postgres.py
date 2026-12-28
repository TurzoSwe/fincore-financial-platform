
import uuid

import pytest
from sqlalchemy import select

from app.models.financial_transaction import FinancialTransaction
from app.models.ledger_entry import LedgerEntry
from app.services import reversal_service, transaction_service


@pytest.mark.asyncio
async def test_successful_transfer_reversal(db_context):
    db = db_context["db"]
    sender = db_context["sender"]
    receiver = db_context["receiver"]
    user = db_context["user"]

    original = await transaction_service.create_transfer(
        db=db,
        user_id=user.id,
        sender_wallet_id=sender.id,
        receiver_wallet_id=receiver.id,
        amount_minor=1000,
        description="Reversal integration test",
    )

    await db.refresh(sender)
    await db.refresh(receiver)

    assert sender.ledger_balance_minor == 9000
    assert receiver.ledger_balance_minor == 3000

    reversal = await reversal_service.reverse_transaction(
        db=db,
        transaction_id=original.id,
        admin_user_id=user.id,
        reason="Integration test reversal",
    )

    await db.refresh(original)
    await db.refresh(sender)
    await db.refresh(receiver)

    assert original.status == "reversed"
    assert reversal.status == "completed"
    assert reversal.transaction_type == "reversal"
    assert reversal.reversal_of_transaction_id == original.id
    assert reversal.reversed_by_user_id == user.id

    assert sender.ledger_balance_minor == 10000
    assert sender.available_balance_minor == 10000

    assert receiver.ledger_balance_minor == 2000
    assert receiver.available_balance_minor == 2000

    result = await db.execute(
        select(LedgerEntry).where(
            LedgerEntry.transaction_id == reversal.id
        )
    )

    reversal_entries = list(result.scalars().all())

    assert len(reversal_entries) == 2

    debit_total = sum(
        entry.amount_minor
        for entry in reversal_entries
        if entry.entry_type == "debit"
    )

    credit_total = sum(
        entry.amount_minor
        for entry in reversal_entries
        if entry.entry_type == "credit"
    )

    assert debit_total == credit_total == 1000


@pytest.mark.asyncio
async def test_duplicate_reversal_is_rejected(db_context):
    db = db_context["db"]
    sender = db_context["sender"]
    receiver = db_context["receiver"]
    user = db_context["user"]

    original = await transaction_service.create_transfer(
        db=db,
        user_id=user.id,
        sender_wallet_id=sender.id,
        receiver_wallet_id=receiver.id,
        amount_minor=500,
        description="Duplicate reversal test",
    )

    await reversal_service.reverse_transaction(
        db=db,
        transaction_id=original.id,
        admin_user_id=user.id,
        reason="First reversal",
    )

    with pytest.raises(
        reversal_service.ReversalConflictError
    ):
        await reversal_service.reverse_transaction(
            db=db,
            transaction_id=original.id,
            admin_user_id=user.id,
            reason="Second reversal",
        )


@pytest.mark.asyncio
async def test_opening_balance_cannot_be_reversed(db_context):
    db = db_context["db"]
    sender = db_context["sender"]
    user = db_context["user"]

    result = await db.execute(
        select(FinancialTransaction).where(
            FinancialTransaction.transaction_type == "opening_balance",
            FinancialTransaction.receiver_wallet_id == sender.id,
        )
    )

    opening_balance = result.scalar_one()

    with pytest.raises(
        reversal_service.ReversalConflictError
    ):
        await reversal_service.reverse_transaction(
            db=db,
            transaction_id=opening_balance.id,
            admin_user_id=user.id,
            reason="Opening balance reversal attempt",
        )


@pytest.mark.asyncio
async def test_nonexistent_transaction_reversal_returns_not_found(
    db_context,
):
    db = db_context["db"]
    user = db_context["user"]

    with pytest.raises(
        reversal_service.TransactionNotFoundError
    ):
        await reversal_service.reverse_transaction(
            db=db,
            transaction_id=uuid.uuid4(),
            admin_user_id=user.id,
            reason="Nonexistent transaction test",
        )
