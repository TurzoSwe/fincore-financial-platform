
import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Wallet(Base):
    __tablename__ = "wallets"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "currency",
            name="uq_wallet_user_currency",
        ),
        CheckConstraint(
            "status IN ('active', 'frozen')",
            name="ck_wallet_status",
        ),
        CheckConstraint(
            "ledger_balance_minor >= 0",
            name="ck_wallet_ledger_balance_nonnegative",
        ),
        CheckConstraint(
            "available_balance_minor >= 0",
            name="ck_wallet_available_balance_nonnegative",
        ),
        CheckConstraint(
            "daily_limit_minor > 0",
            name="ck_wallet_daily_limit_positive",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        ForeignKey("currencies.code", ondelete="RESTRICT"),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="active",
        server_default="active",
    )

    ledger_balance_minor: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    available_balance_minor: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    daily_limit_minor: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=1000000,
        server_default=text("1000000"),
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
