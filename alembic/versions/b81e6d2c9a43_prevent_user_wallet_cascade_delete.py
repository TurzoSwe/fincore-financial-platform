"""Prevent user deletion from cascading to wallets.

Revision ID: b81e6d2c9a43
Revises: f7c2a91d4e60
"""

from typing import Sequence, Union

from alembic import op


revision: str = "b81e6d2c9a43"
down_revision: Union[str, Sequence[str], None] = "f7c2a91d4e60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "wallets_user_id_fkey",
        "wallets",
        type_="foreignkey",
    )

    op.create_foreign_key(
        "wallets_user_id_fkey",
        "wallets",
        "users",
        ["user_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(
        "wallets_user_id_fkey",
        "wallets",
        type_="foreignkey",
    )

    op.create_foreign_key(
        "wallets_user_id_fkey",
        "wallets",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )