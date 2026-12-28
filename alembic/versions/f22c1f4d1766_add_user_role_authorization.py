
"""Add user role authorization."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f22c1f4d1766"
down_revision: Union[str, Sequence[str], None] = "b281510e6ffc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "role",
            sa.String(length=20),
            nullable=False,
            server_default="customer",
        ),
    )

    op.create_check_constraint(
        "ck_users_role",
        "users",
        "role IN ('customer', 'admin')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_users_role",
        "users",
        type_="check",
    )

    op.drop_column("users", "role")
