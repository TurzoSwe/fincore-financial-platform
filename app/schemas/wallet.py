
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class WalletCreate(BaseModel):
    currency: str = Field(
        min_length=3,
        max_length=3,
        pattern=r"^[A-Z]{3}$",
        description="Three-letter uppercase ISO currency code",
    )

    daily_limit_minor: int = Field(
        default=1000000,
        gt=0,
    )


class WalletResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    currency: str
    status: str
    ledger_balance_minor: int
    available_balance_minor: int
    daily_limit_minor: int
    created_at: datetime
    updated_at: datetime


class WalletStatusUpdate(BaseModel):
    status: Literal["active", "frozen"]
