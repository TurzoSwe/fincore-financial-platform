"""Prevent TRUNCATE on ledger entries."""

from typing import Sequence, Union

from alembic import op


revision: str = "b281510e6ffc"
down_revision: Union[str, Sequence[str], None] = "5bd8931c5099"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE TRIGGER trg_ledger_entries_no_truncate
        BEFORE TRUNCATE
        ON ledger_entries
        FOR EACH STATEMENT
        EXECUTE FUNCTION prevent_ledger_entry_mutation();
    """)


def downgrade() -> None:
    op.execute("""
        DROP TRIGGER IF EXISTS trg_ledger_entries_no_truncate
        ON ledger_entries;
    """)