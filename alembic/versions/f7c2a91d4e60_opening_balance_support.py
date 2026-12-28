
"""Add opening balance transaction and ledger account support."""

from typing import Sequence, Union

from alembic import op


revision: str = "f7c2a91d4e60"
down_revision: Union[str, Sequence[str], None] = "329e1672d390"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_financial_transaction_type",
        "financial_transactions",
        type_="check",
    )

    op.create_check_constraint(
        "ck_financial_transaction_type",
        "financial_transactions",
        """
        transaction_type IN (
            'deposit',
            'withdrawal',
            'transfer',
            'reversal',
            'opening_balance'
        )
        """,
    )

    op.drop_constraint(
        "ck_ledger_entry_account_reference",
        "ledger_entries",
        type_="check",
    )

    op.create_check_constraint(
        "ck_ledger_entry_account_reference",
        "ledger_entries",
        """
        (
            wallet_id IS NOT NULL
            AND account_code IS NULL
        )
        OR
        (
            wallet_id IS NULL
            AND account_code IN (
                'EXTERNAL_CLEARING',
                'OPENING_BALANCE_CLEARING'
            )
        )
        """,
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_ledger_entry_account_reference",
        "ledger_entries",
        type_="check",
    )

    op.create_check_constraint(
        "ck_ledger_entry_account_reference",
        "ledger_entries",
        """
        (wallet_id IS NOT NULL AND account_code IS NULL)
        OR
        (
            wallet_id IS NULL
            AND account_code = 'EXTERNAL_CLEARING'
        )
        """,
    )

    op.drop_constraint(
        "ck_financial_transaction_type",
        "financial_transactions",
        type_="check",
    )

    op.create_check_constraint(
        "ck_financial_transaction_type",
        "financial_transactions",
        """
        transaction_type IN (
            'deposit',
            'withdrawal',
            'transfer',
            'reversal'
        )
        """,
    )
