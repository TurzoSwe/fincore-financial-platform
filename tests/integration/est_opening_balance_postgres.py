
import pytest
from sqlalchemy import select

from app.models.financial_transaction import FinancialTransaction
from app.models.ledger_entry import LedgerEntry


@pytest.mark.asyncio
async def test_opening_balance_creates_balanced_ledger_entries(
    db_context,
):
    db = db_context["db"]
    sender = db_context["sender"]

    result = await db.execute(
        select(FinancialTransaction).where(
            FinancialTransaction.receiver_wallet_id == sender.id,
            FinancialTransaction.transaction_type == "opening_balance",
        )
    )

    transaction = result.scalar_one()

    assert transaction.status == "completed"
    assert transaction.amount_minor == 10000
    assert transaction.receiver_wallet_id == sender.id
    assert transaction.sender_wallet_id is None

    entries_result = await db.execute(
        select(LedgerEntry).where(
            LedgerEntry.transaction_id == transaction.id
        )
    )

    entries = list(entries_result.scalars().all())

    assert len(entries) == 2

    debit_entries = [
        entry for entry in entries
        if entry.entry_type == "debit"
    ]

    credit_entries = [
        entry for entry in entries
        if entry.entry_type == "credit"
    ]

    assert len(debit_entries) == 1
    assert len(credit_entries) == 1

    assert debit_entries[0].account_code == (
        "OPENING_BALANCE_CLEARING"
    )
    assert debit_entries[0].wallet_id is None
    assert debit_entries[0].amount_minor == 10000

    assert credit_entries[0].wallet_id == sender.id
    assert credit_entries[0].amount_minor == 10000

    assert sender.ledger_balance_minor == 10000
    assert sender.available_balance_minor == 10000


@pytest.mark.asyncio
async def test_opening_balance_cannot_be_created_twice(
    db_context,
):
    db = db_context["db"]
    sender = db_context["sender"]

    from app.services.opening_balance_service import (
        create_opening_balance,
    )

    with pytest.raises(ValueError, match="zero-balance wallet"):
        await create_opening_balance(
            db=db,
            wallet_id=sender.id,
            amount_minor=5000,
            source_reference="DUPLICATE-TEST",
            reason="Testing duplicate opening balance",
        )


@pytest.mark.asyncio
async def test_opening_balance_rejects_zero_amount(
    db_context,
):
    db = db_context["db"]
    receiver = db_context["receiver"]

    from app.services.opening_balance_service import (
        create_opening_balance,
    )

    with pytest.raises(ValueError, match="greater than zero|out of range"):
        await create_opening_balance(
            db=db,
            wallet_id=receiver.id,
            amount_minor=0,
            source_reference="INVALID-AMOUNT-TEST",
            reason="Testing invalid amount",
        )
