import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ledger_entry import LedgerEntry


async def create_entries(
    db: AsyncSession,
    entries: list[LedgerEntry],
) -> None:
    db.add_all(entries)
    await db.flush()


async def get_entries_by_transaction(
    db: AsyncSession,
    transaction_id: uuid.UUID,
) -> list[LedgerEntry]:
    result = await db.execute(
        select(LedgerEntry)
        .where(LedgerEntry.transaction_id == transaction_id)
        .order_by(LedgerEntry.created_at.asc())
    )

    return list(result.scalars().all())
