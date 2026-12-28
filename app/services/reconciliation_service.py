
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ledger_entry import LedgerEntry
from app.models.wallet import Wallet


async def reconcile_wallet_balances(
    db: AsyncSession,
) -> dict:
    net_ledger_balance = func.coalesce(
        func.sum(
            case(
                (
                    LedgerEntry.entry_type == "credit",
                    LedgerEntry.amount_minor,
                ),
                (
                    LedgerEntry.entry_type == "debit",
                    -LedgerEntry.amount_minor,
                ),
                else_=0,
            )
        ),
        0,
    )

    statement = (
        select(Wallet, net_ledger_balance.label("calculated_balance"))
        .outerjoin(
            LedgerEntry,
            LedgerEntry.wallet_id == Wallet.id,
        )
        .group_by(Wallet.id)
        .order_by(Wallet.id)
    )

    result = await db.execute(statement)

    discrepancies = []
    checked_wallets = 0

    for wallet, calculated_balance in result.all():
        checked_wallets += 1

        calculated_balance = int(calculated_balance)

        balance_checks = {
            "ledger_balance": int(wallet.ledger_balance_minor),
            "available_balance": int(wallet.available_balance_minor),
        }

        for balance_type, stored_balance in balance_checks.items():
            if stored_balance != calculated_balance:
                discrepancies.append(
                    {
                        "wallet_id": str(wallet.id),
                        "balance_type": balance_type,
                        "stored_balance_minor": stored_balance,
                        "calculated_balance_minor": calculated_balance,
                        "difference_minor": (
                            stored_balance - calculated_balance
                        ),
                    }
                )

    return {
        "checked_wallets": checked_wallets,
        "discrepancy_count": len(discrepancies),
        "is_balanced": len(discrepancies) == 0,
        "discrepancies": discrepancies,
    }
