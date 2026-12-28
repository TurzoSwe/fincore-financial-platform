
"""add financial transactions and ledger entries"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers
revision: str = "a6a5cc62f897"
down_revision: Union[str, Sequence[str], None] = "78f8ec1b8ece"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Remove the old hardcoded currency restriction.
    op.drop_constraint(
        "ck_wallet_supported_currency",
        "wallets",
        type_="check",
    )

    # Add the currency master foreign key to wallets.
    op.create_foreign_key(
        "fk_wallets_currency_currencies",
        "wallets",
        "currencies",
        ["currency"],
        ["code"],
        ondelete="RESTRICT",
    )

    # Create financial transactions table.
    op.create_table(
        "financial_transactions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("reference", sa.String(100), nullable=False),
        sa.Column("transaction_type", sa.String(20), nullable=False),
        sa.Column(
            "status",
            sa.String(20),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("sender_wallet_id", sa.Uuid(), nullable=True),
        sa.Column("receiver_wallet_id", sa.Uuid(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'completed', 'failed', 'reversed')",
            name="ck_financial_transaction_status",
        ),
        sa.CheckConstraint(
            "transaction_type IN "
            "('deposit', 'withdrawal', 'transfer', 'reversal')",
            name="ck_financial_transaction_type",
        ),
        sa.CheckConstraint(
            "amount_minor > 0",
            name="ck_financial_transaction_amount_positive",
        ),
        sa.ForeignKeyConstraint(
            ["currency"],
            ["currencies.code"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["receiver_wallet_id"],
            ["wallets.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["sender_wallet_id"],
            ["wallets.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "reference",
            name="uq_financial_transaction_reference",
        ),
    )

    # Create ledger entries table.
    op.create_table(
        "ledger_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("transaction_id", sa.Uuid(), nullable=False),
        sa.Column("wallet_id", sa.Uuid(), nullable=True),
        sa.Column("account_code", sa.String(50), nullable=True),
        sa.Column("entry_type", sa.String(10), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "entry_type IN ('debit', 'credit')",
            name="ck_ledger_entry_type",
        ),
        sa.CheckConstraint(
            "amount_minor > 0",
            name="ck_ledger_entry_amount_positive",
        ),
        sa.CheckConstraint(
            "(wallet_id IS NOT NULL AND account_code IS NULL) OR "
            "(wallet_id IS NULL AND "
            "account_code = 'EXTERNAL_CLEARING')",
            name="ck_ledger_entry_account_reference",
        ),
        sa.ForeignKeyConstraint(
            ["currency"],
            ["currencies.code"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["financial_transactions.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["wallet_id"],
            ["wallets.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_ledger_entries_transaction_id",
        "ledger_entries",
        ["transaction_id"],
        unique=False,
    )


def downgrade() -> None:
    # Remove the new tables first.
    op.drop_index(
        "ix_ledger_entries_transaction_id",
        table_name="ledger_entries",
    )

    op.drop_table("ledger_entries")
    op.drop_table("financial_transactions")

    # Remove the currency foreign key from wallets.
    op.drop_constraint(
        "fk_wallets_currency_currencies",
        "wallets",
        type_="foreignkey",
    )

    # Restore the original currency restriction.
    op.create_check_constraint(
        "ck_wallet_supported_currency",
        "wallets",
        "currency IN ('BDT', 'USD', 'EUR')",
    )
