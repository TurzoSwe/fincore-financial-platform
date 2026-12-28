
"""add transaction idempotency fields

Revision ID: 329e1672d390
Revises: a6a5cc62f897
Create Date: 2026-12-20 19:36:19.181526

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "329e1672d390"
down_revision: Union[str, Sequence[str], None] = "a6a5cc62f897"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "financial_transactions",
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
    )

    op.add_column(
        "financial_transactions",
        sa.Column("idempotency_owner_id", sa.Uuid(), nullable=True),
    )

    op.add_column(
        "financial_transactions",
        sa.Column("request_hash", sa.String(length=64), nullable=True),
    )

    op.create_foreign_key(
        "fk_financial_transactions_idempotency_owner_id_users",
        "financial_transactions",
        "users",
        ["idempotency_owner_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_unique_constraint(
        "uq_transaction_idempotency_owner_key",
        "financial_transactions",
        ["idempotency_owner_id", "idempotency_key"],
    )

    op.create_check_constraint(
        "ck_transaction_idempotency_fields",
        "financial_transactions",
        """
        (
            idempotency_key IS NULL
            AND idempotency_owner_id IS NULL
            AND request_hash IS NULL
        )
        OR
        (
            idempotency_key IS NOT NULL
            AND idempotency_owner_id IS NOT NULL
            AND request_hash IS NOT NULL
        )
        """,
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_transaction_idempotency_fields",
        "financial_transactions",
        type_="check",
    )

    op.drop_constraint(
        "uq_transaction_idempotency_owner_key",
        "financial_transactions",
        type_="unique",
    )

    op.drop_constraint(
        "fk_financial_transactions_idempotency_owner_id_users",
        "financial_transactions",
        type_="foreignkey",
    )

    op.drop_column("financial_transactions", "request_hash")
    op.drop_column("financial_transactions", "idempotency_owner_id")
    op.drop_column("financial_transactions", "idempotency_key")
