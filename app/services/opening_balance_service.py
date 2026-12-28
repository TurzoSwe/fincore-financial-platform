
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.currency import Currency
from app.models.financial_transaction import FinancialTransaction
from app.models.ledger_entry import LedgerEntry
from app.models.wallet import Wallet
from app.services.transaction_service import (
    generate_reference,
    _save_transaction,
)


MAX_BIGINT = 9_223_372_036_854_775_807


async def create_opening_balance(
    db: AsyncSession,
    wallet_id: uuid.UUID,
    amount_minor: int,
    source_reference: str,
    reason: str,
) -> FinancialTransaction:
    """
    Create a one-time opening balance for an empty wallet.

    Internal operation only. Do not expose through a public API.
    """

    try:
        if not isinstance(amount_minor, int) or isinstance(amount_minor, bool):
            raise ValueError("Amount must be an integer.")

        if amount_minor <= 0 or amount_minor > MAX_BIGINT:
            raise ValueError("Opening balance amount is out of range.")

        if not isinstance(source_reference, str) or not source_reference.strip():
            raise ValueError("Source reference is required.")

        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("Opening balance reason is required.")

        source_reference = source_reference.strip()
        reason = reason.strip()

        if len(source_reference) > 100:
            raise ValueError("Source reference is too long.")

        if len(reason) > 500:
            raise ValueError("Opening balance reason is too long.")

        wallet_result = await db.execute(
            select(Wallet)
            .where(Wallet.id == wallet_id)
            .with_for_update()
        )
        wallet = wallet_result.scalar_one_or_none()

        if wallet is None:
            raise ValueError("Wallet not found.")

        if wallet.status != "active":
            raise ValueError("Opening balance requires an active wallet.")

        if (
            wallet.ledger_balance_minor != 0
            or wallet.available_balance_minor != 0
        ):
            raise ValueError("Opening balance requires a zero-balance wallet.")

        currency = await db.get(Currency, wallet.currency)

        if currency is None or not currency.is_active:
            raise ValueError("Wallet currency is unavailable.")

        existing_entries = await db.execute(
            select(LedgerEntry.id)
            .where(LedgerEntry.wallet_id == wallet.id)
            .limit(1)
        )

        if existing_entries.scalar_one_or_none() is not None:
            raise ValueError("Wallet already has ledger history.")

        existing_opening = await db.execute(
            select(FinancialTransaction.id)
            .where(
                FinancialTransaction.receiver_wallet_id == wallet.id,
                FinancialTransaction.transaction_type == "opening_balance",
            )
            .limit(1)
        )

        if existing_opening.scalar_one_or_none() is not None:
            raise ValueError("Opening balance already exists.")

        if (
            amount_minor > MAX_BIGINT - wallet.ledger_balance_minor
            or amount_minor > MAX_BIGINT - wallet.available_balance_minor
        ):
            raise ValueError("Opening balance exceeds wallet limit.")

        wallet.ledger_balance_minor += amount_minor
        wallet.available_balance_minor += amount_minor

        transaction = FinancialTransaction(
            reference=generate_reference(),
            transaction_type="opening_balance",
            status="pending",
            amount_minor=amount_minor,
            currency=wallet.currency,
            sender_wallet_id=None,
            receiver_wallet_id=wallet.id,
            description=(
                f"Opening balance | source={source_reference} "
                f"| reason={reason}"
            ),
        )

        entries = [
            LedgerEntry(
                wallet_id=None,
                account_code="OPENING_BALANCE_CLEARING",
                entry_type="debit",
                amount_minor=amount_minor,
                currency=wallet.currency,
            ),
            LedgerEntry(
                wallet_id=wallet.id,
                account_code=None,
                entry_type="credit",
                amount_minor=amount_minor,
                currency=wallet.currency,
            ),
        ]

        return await _save_transaction(
            db,
            transaction,
            entries,
        )

    except Exception:
        await db.rollback()
        raise
