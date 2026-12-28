
"""add transaction reversal fields

Revision ID: 2f1526fa9a90
Revises: f22c1f4d1766
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "2f1526fa9a90"
down_revision: Union[str, Sequence[str], None] = "f22c1f4d1766"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "financial_transactions",
        sa.Column(
            "reversal_of_transaction_id",
            sa.Uuid(),
            nullable=True,
        ),
    )

    op.add_column(
        "financial_transactions",
        sa.Column(
            "reversed_by_user_id",
            sa.Uuid(),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_financial_transactions_reversal_of",
        "financial_transactions",
        "financial_transactions",
        ["reversal_of_transaction_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_foreign_key(
        "fk_financial_transactions_reversed_by_user",
        "financial_transactions",
        "users",
        ["reversed_by_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_unique_constraint(
        "uq_transaction_reversal_original",
        "financial_transactions",
        ["reversal_of_transaction_id"],
    )

    op.create_check_constraint(
        "ck_transaction_reversal_fields",
        "financial_transactions",
        """
        (
            transaction_type = 'reversal'
            AND reversal_of_transaction_id IS NOT NULL
            AND reversed_by_user_id IS NOT NULL
        )
        OR
        (
            transaction_type != 'reversal'
            AND reversal_of_transaction_id IS NULL
            AND reversed_by_user_id IS NULL
        )
        """,
    )

    op.create_check_constraint(
        "ck_transaction_cannot_reverse_itself",
        "financial_transactions",
        """
        reversal_of_transaction_id IS NULL
        OR reversal_of_transaction_id != id
        """,
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_transaction_cannot_reverse_itself",
        "financial_transactions",
        type_="check",
    )

    op.drop_constraint(
        "ck_transaction_reversal_fields",
        "financial_transactions",
        type_="check",
    )

    op.drop_constraint(
        "uq_transaction_reversal_original",
        "financial_transactions",
        type_="unique",
    )

    op.drop_constraint(
        "fk_financial_transactions_reversed_by_user",
        "financial_transactions",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_financial_transactions_reversal_of",
        "financial_transactions",
        type_="foreignkey",
    )

    op.drop_column(
        "financial_transactions",
        "reversed_by_user_id",
    )

    op.drop_column(
        "financial_transactions",
        "reversal_of_transaction_id",
    )
