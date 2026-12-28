import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.financial_transaction import FinancialTransaction
from app.models.ledger_entry import LedgerEntry


async def create_transaction(
    db: AsyncSession,
    transaction: FinancialTransaction,
) -> FinancialTransaction:
    db.add(transaction)
    await db.flush()
    return transaction


async def create_ledger_entries(
    db: AsyncSession,
    entries: list[LedgerEntry],
) -> None:
    db.add_all(entries)
    await db.flush()


async def get_transaction(
    db: AsyncSession,
    transaction_id: uuid.UUID,
) -> FinancialTransaction | None:
    result = await db.execute(
        select(FinancialTransaction).where(
            FinancialTransaction.id == transaction_id
        )
    )
    return result.scalar_one_or_none()


async def get_transaction_by_reference(
    db: AsyncSession,
    reference: str,
) -> FinancialTransaction | None:
    result = await db.execute(
        select(FinancialTransaction).where(
            FinancialTransaction.reference == reference
        )
    )
    return result.scalar_one_or_none()


async def get_transaction_ledger_entries(
    db: AsyncSession,
    transaction_id: uuid.UUID,
) -> list[LedgerEntry]:
    result = await db.execute(
        select(LedgerEntry)
        .where(LedgerEntry.transaction_id == transaction_id)
        .order_by(LedgerEntry.created_at.asc())
    )
    return list(result.scalars().all())