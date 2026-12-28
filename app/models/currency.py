
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Currency(Base):
    __tablename__ = "currencies"

    __table_args__ = (
        CheckConstraint(
            "length(code) = 3 AND code = upper(code)",
            name="ck_currency_code_format",
        ),
        CheckConstraint(
            "minor_unit BETWEEN 0 AND 4",
            name="ck_currency_minor_unit",
        ),
    )

    code: Mapped[str] = mapped_column(
        String(3),
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    symbol: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    minor_unit: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=2,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
