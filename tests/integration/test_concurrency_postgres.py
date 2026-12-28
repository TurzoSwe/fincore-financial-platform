
import asyncio

import pytest
from sqlalchemy import func, select

from app.models.financial_transaction import FinancialTransaction
from app.models.ledger_entry import LedgerEntry
from app.models.wallet import Wallet
from app.services import transaction_service


@pytest.mark.asyncio
async def test_concurrent_withdrawals_prevent_overdraft(db_context):
    session_factory = db_context["session_factory"]

    user_id = db_context["user"].id
    sender_wallet_id = db_context["sender"].id

    async def make_withdrawal():
        async with session_factory() as session:
            return await transaction_service.create_withdrawal(
                db=session,
                user_id=user_id,
                sender_wallet_id=sender_wallet_id,
                amount_minor=7000,
                description="Concurrent withdrawal test",
            )

    results = await asyncio.gather(
        make_withdrawal(),
        make_withdrawal(),
        return_exceptions=True,
    )

    successful_transactions = [
        result
        for result in results
        if isinstance(result, FinancialTransaction)
    ]

    failed_requests = [
        result
        for result in results
        if isinstance(result, ValueError)
    ]

    assert len(successful_transactions) == 1
    assert len(failed_requests) == 1

    async with session_factory() as session:
        wallet_result = await session.execute(
            select(Wallet).where(
                Wallet.id == sender_wallet_id
            )
        )
        wallet = wallet_result.scalar_one()

        assert wallet.ledger_balance_minor == 3000
        assert wallet.available_balance_minor == 3000

        transaction_count_result = await session.execute(
            select(func.count(FinancialTransaction.id)).where(
                FinancialTransaction.sender_wallet_id
                == sender_wallet_id,
                FinancialTransaction.transaction_type == "withdrawal",
                FinancialTransaction.status == "completed",
            )
        )

        transaction_count = transaction_count_result.scalar_one()

        assert transaction_count == 1

        transaction_id = successful_transactions[0].id

        ledger_result = await session.execute(
            select(LedgerEntry).where(
                LedgerEntry.transaction_id == transaction_id
            )
        )

        entries = list(ledger_result.scalars().all())

        assert len(entries) == 2

        debit_total = sum(
            entry.amount_minor
            for entry in entries
            if entry.entry_type == "debit"
        )

        credit_total = sum(
            entry.amount_minor
            for entry in entries
            if entry.entry_type == "credit"
        )

        assert debit_total == 7000
        assert credit_total == 7000
