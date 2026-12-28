
import pytest

from app.services.reconciliation_service import (
    reconcile_wallet_balances,
)


@pytest.mark.asyncio
async def test_reconciliation_passes_with_ledger_backed_opening_balances(
    db_context,
):
    db = db_context["db"]

    result = await reconcile_wallet_balances(db)

    assert result["is_balanced"] is True
    assert result["discrepancy_count"] == 0
    assert result["discrepancies"] == []


@pytest.mark.asyncio
async def test_reconciliation_detects_additional_balance_mismatch(
    db_context,
):
    db = db_context["db"]
    sender = db_context["sender"]

    sender.ledger_balance_minor += 500
    await db.commit()

    result = await reconcile_wallet_balances(db)

    discrepancies = {
        (item["wallet_id"], item["balance_type"]): item
        for item in result["discrepancies"]
    }

    assert result["is_balanced"] is False
    assert result["discrepancy_count"] == 1

    key = (str(sender.id), "ledger_balance")
    assert key in discrepancies

    assert discrepancies[key]["difference_minor"] == 500


@pytest.mark.asyncio
async def test_reconciliation_detects_available_balance_mismatch(
    db_context,
):
    db = db_context["db"]
    sender = db_context["sender"]

    sender.available_balance_minor += 500
    await db.commit()

    result = await reconcile_wallet_balances(db)

    discrepancies = {
        (item["wallet_id"], item["balance_type"]): item
        for item in result["discrepancies"]
    }

    assert result["is_balanced"] is False
    assert result["discrepancy_count"] == 1

    key = (str(sender.id), "available_balance")
    assert key in discrepancies

    assert discrepancies[key]["stored_balance_minor"] == (
        sender.available_balance_minor
    )
    assert discrepancies[key]["difference_minor"] == 500


@pytest.mark.asyncio
async def test_reconciliation_does_not_modify_wallet_balance(
    db_context,
):
    db = db_context["db"]
    sender = db_context["sender"]

    original_ledger_balance = sender.ledger_balance_minor
    original_available_balance = sender.available_balance_minor

    await reconcile_wallet_balances(db)
    await db.refresh(sender)

    assert sender.ledger_balance_minor == original_ledger_balance
    assert sender.available_balance_minor == original_available_balance
