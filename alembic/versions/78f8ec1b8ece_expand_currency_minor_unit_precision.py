
"""expand currency minor unit precision"""

from alembic import op


# Revision identifiers
revision = "78f8ec1b8ece"
down_revision = "ef10549ef2fd"

branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_currency_minor_unit",
        "currencies",
        type_="check",
    )

    op.create_check_constraint(
        "ck_currency_minor_unit",
        "currencies",
        "minor_unit BETWEEN 0 AND 4",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_currency_minor_unit",
        "currencies",
        type_="check",
    )

    op.create_check_constraint(
        "ck_currency_minor_unit",
        "currencies",
        "minor_unit BETWEEN 0 AND 3",
    )
