
"""Add immutable ledger entries trigger."""

from typing import Sequence, Union

from alembic import op


revision: str = "5bd8931c5099"
down_revision: Union[str, Sequence[str], None] = "b81e6d2c9a43"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE OR REPLACE FUNCTION prevent_ledger_entry_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION
                'Ledger entries are immutable. Create a reversal entry instead.';
        END;
        $$ LANGUAGE plpgsql;
    """)

    op.execute("""
        CREATE TRIGGER trg_ledger_entries_immutable
        BEFORE UPDATE OR DELETE
        ON ledger_entries
        FOR EACH ROW
        EXECUTE FUNCTION prevent_ledger_entry_mutation();
    """)


def downgrade() -> None:
    op.execute("""
        DROP TRIGGER IF EXISTS trg_ledger_entries_immutable
        ON ledger_entries;
    """)

    op.execute("""
        DROP FUNCTION IF EXISTS prevent_ledger_entry_mutation();
    """)
