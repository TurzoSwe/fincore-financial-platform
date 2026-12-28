
import pytest

from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import DBAPIError

from app.models.ledger_entry import LedgerEntry


@pytest.mark.asyncio
async def test_ledger_entry_update_is_blocked(db_context):
    db = db_context["db"]

    result = await db.execute(
        select(LedgerEntry).limit(1)
    )
    ledger_entry = result.scalar_one()

    original_id = ledger_entry.id
    original_amount = ledger_entry.amount_minor

    with pytest.raises(DBAPIError):
        await db.execute(
            update(LedgerEntry)
            .where(LedgerEntry.id == original_id)
            .values(amount_minor=original_amount)
        )

    await db.rollback()

    result = await db.execute(
        select(LedgerEntry).where(
            LedgerEntry.id == original_id
        )
    )
    persisted_entry = result.scalar_one()

    assert persisted_entry.amount_minor == original_amount


@pytest.mark.asyncio
async def test_ledger_entry_delete_is_blocked(db_context):
    db = db_context["db"]

    result = await db.execute(
        select(LedgerEntry).limit(1)
    )
    ledger_entry = result.scalar_one()

    original_id = ledger_entry.id

    with pytest.raises(DBAPIError):
        await db.execute(
            delete(LedgerEntry).where(
                LedgerEntry.id == original_id
            )
        )

    await db.rollback()

    result = await db.execute(
        select(LedgerEntry).where(
            LedgerEntry.id == original_id
        )
    )

    assert result.scalar_one_or_none() is not None


@pytest.mark.asyncio
async def test_ledger_entry_truncate_is_blocked(db_context):
    db = db_context["db"]

    result = await db.execute(
        select(LedgerEntry.id).limit(1)
    )
    original_id = result.scalar_one()

    with pytest.raises(DBAPIError):
        await db.execute(
            text("TRUNCATE TABLE ledger_entries")
        )

    await db.rollback()

    result = await db.execute(
        select(LedgerEntry.id).where(
            LedgerEntry.id == original_id
        )
    )

    assert result.scalar_one_or_none() is not None
