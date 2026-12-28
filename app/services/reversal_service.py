import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.financial_transaction import FinancialTransaction
from app.models.ledger_entry import LedgerEntry
from app.services.transaction_service import (
    generate_reference,
    _check_balance_capacity,
    _lock_wallets,
)


class TransactionNotFoundError(ValueError):
    """Raised when the original transaction does not exist."""


class ReversalConflictError(ValueError):
    """Raised when a transaction cannot be reversed."""


async def reverse_transaction(
    db: AsyncSession,
    transaction_id: uuid.UUID,
    admin_user_id: uuid.UUID,
    reason: str,
) -> FinancialTransaction:

    try:
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("Reversal reason is required.")

        reason = reason.strip()

        if len(reason) > 400:
            raise ValueError("Reversal reason is too long.")

        result = await db.execute(
            select(FinancialTransaction)
            .where(FinancialTransaction.id == transaction_id)
            .with_for_update()
        )

        original = result.scalar_one_or_none()

        if original is None:
            raise TransactionNotFoundError(
                "Original transaction not found."
            )

        if original.status != "completed":
            raise ReversalConflictError(
                "Only completed transactions can be reversed."
            )

        if original.transaction_type not in (
            "deposit",
            "withdrawal",
            "transfer",
        ):
            raise ReversalConflictError(
                "This transaction type cannot be reversed."
            )

        existing_reversal = await db.execute(
            select(FinancialTransaction.id).where(
                FinancialTransaction.reversal_of_transaction_id
                == original.id
            )
        )

        if existing_reversal.scalar_one_or_none() is not None:
            raise ReversalConflictError(
                "This transaction has already been reversed."
            )

        entries_result = await db.execute(
            select(LedgerEntry)
            .where(LedgerEntry.transaction_id == original.id)
            .order_by(LedgerEntry.id)
        )

        original_entries = list(entries_result.scalars().all())

        if len(original_entries) != 2:
            raise ReversalConflictError(
                "Original ledger entries are invalid."
            )

        debit_entries = [
            entry
            for entry in original_entries
            if entry.entry_type == "debit"
        ]

        credit_entries = [
            entry
            for entry in original_entries
            if entry.entry_type == "credit"
        ]

        if len(debit_entries) != 1 or len(credit_entries) != 1:
            raise ReversalConflictError(
                "Original ledger must contain one debit and one credit."
            )

        debit_entry = debit_entries[0]
        credit_entry = credit_entries[0]

        if (
            debit_entry.amount_minor != original.amount_minor
            or credit_entry.amount_minor != original.amount_minor
            or debit_entry.currency != original.currency
            or credit_entry.currency != original.currency
        ):
            raise ReversalConflictError(
                "Original ledger entries failed validation."
            )

        if (
            debit_entry.wallet_id != original.sender_wallet_id
            or credit_entry.wallet_id != original.receiver_wallet_id
        ):
            raise ReversalConflictError(
                "Original ledger wallet references are invalid."
            )

        wallet_ids = [
            entry.wallet_id
            for entry in original_entries
            if entry.wallet_id is not None
        ]

        wallets = {}

        if wallet_ids:
            wallets = await _lock_wallets(db, wallet_ids)

        reversal_entries = []

        for entry in original_entries:
            reversal_type = (
                "credit" if entry.entry_type == "debit" else "debit"
            )

            if entry.wallet_id is not None:
                wallet = wallets.get(entry.wallet_id)

                if wallet is None:
                    raise ReversalConflictError(
                        "A wallet referenced by the ledger was not found."
                    )

                if reversal_type == "debit":
                    if (
                        wallet.ledger_balance_minor < entry.amount_minor
                        or wallet.available_balance_minor < entry.amount_minor
                    ):
                        raise ReversalConflictError(
                            "Insufficient wallet balance for reversal."
                        )

                    wallet.ledger_balance_minor -= entry.amount_minor
                    wallet.available_balance_minor -= entry.amount_minor

                else:
                    _check_balance_capacity(wallet, entry.amount_minor)

                    wallet.ledger_balance_minor += entry.amount_minor
                    wallet.available_balance_minor += entry.amount_minor

            reversal_entries.append(
                LedgerEntry(
                    wallet_id=entry.wallet_id,
                    account_code=entry.account_code,
                    entry_type=reversal_type,
                    amount_minor=entry.amount_minor,
                    currency=entry.currency,
                )
            )

        description = (
            f"Reversal of {original.reference}. Reason: {reason}"
        )

        reversal = FinancialTransaction(
            reference=generate_reference(),
            transaction_type="reversal",
            status="pending",
            amount_minor=original.amount_minor,
            currency=original.currency,
            sender_wallet_id=original.receiver_wallet_id,
            receiver_wallet_id=original.sender_wallet_id,
            description=description,
            reversal_of_transaction_id=original.id,
            reversed_by_user_id=admin_user_id,
        )

        db.add(reversal)
        await db.flush()

        for entry in reversal_entries:
            entry.transaction_id = reversal.id

        db.add_all(reversal_entries)
        await db.flush()

        reversal_debits = sum(
            entry.amount_minor
            for entry in reversal_entries
            if entry.entry_type == "debit"
        )

        reversal_credits = sum(
            entry.amount_minor
            for entry in reversal_entries
            if entry.entry_type == "credit"
        )

        if (
            reversal_debits != reversal_credits
            or reversal_debits != original.amount_minor
        ):
            raise ValueError(
                "Reversal ledger entries are not balanced."
            )

        original.status = "reversed"
        reversal.status = "completed"

        await db.commit()
        await db.refresh(reversal)

        return reversal

    except IntegrityError as exc:
        await db.rollback()

        existing_reversal = await db.execute(
            select(FinancialTransaction.id).where(
                FinancialTransaction.reversal_of_transaction_id
                == transaction_id
            )
        )

        if existing_reversal.scalar_one_or_none() is not None:
            raise ReversalConflictError(
                "This transaction has already been reversed."
            ) from exc

        raise

    except Exception:
        await db.rollback()
        raise