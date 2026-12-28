
import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FinancialTransaction(Base):
    __tablename__ = "financial_transactions"

    __table_args__ = (
        CheckConstraint(
            "transaction_type IN "
            "('deposit', 'withdrawal', 'transfer', 'reversal', 'opening_balance')",
            name="ck_financial_transaction_type",
        ),
        CheckConstraint(
            "status IN ('pending', 'completed', 'failed', 'reversed')",
            name="ck_financial_transaction_status",
        ),
        CheckConstraint(
            "amount_minor > 0",
            name="ck_financial_transaction_amount_positive",
        ),
        CheckConstraint(
            """
            (idempotency_key IS NULL
             AND idempotency_owner_id IS NULL
             AND request_hash IS NULL)
            OR
            (idempotency_key IS NOT NULL
             AND idempotency_owner_id IS NOT NULL
             AND request_hash IS NOT NULL)
            """,
            name="ck_transaction_idempotency_fields",
        ),
        CheckConstraint(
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
            name="ck_transaction_reversal_fields",
        ),
        CheckConstraint(
            """
            reversal_of_transaction_id IS NULL
            OR reversal_of_transaction_id != id
            """,
            name="ck_transaction_cannot_reverse_itself",
        ),
        UniqueConstraint(
            "reference",
            name="uq_financial_transaction_reference",
        ),
        UniqueConstraint(
            "idempotency_owner_id",
            "idempotency_key",
            name="uq_transaction_idempotency_owner_key",
        ),
        UniqueConstraint(
            "reversal_of_transaction_id",
            name="uq_transaction_reversal_original",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    reference: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    transaction_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    amount_minor: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )

    sender_wallet_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("wallets.id", ondelete="RESTRICT"),
        nullable=True,
    )

    receiver_wallet_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("wallets.id", ondelete="RESTRICT"),
        nullable=True,
    )

    reversal_of_transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_transactions.id", ondelete="RESTRICT"),
        nullable=True,
    )

    reversed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    idempotency_key: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    idempotency_owner_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    request_hash: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
