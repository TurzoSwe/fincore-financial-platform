
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


MAX_BIGINT = 9_223_372_036_854_775_807


class DepositRequest(BaseModel):
    receiver_wallet_id: uuid.UUID
    amount_minor: int = Field(
        strict=True,
        gt=0,
        le=MAX_BIGINT,
    )
    description: str | None = Field(
        default=None,
        max_length=500,
    )


class WithdrawalRequest(BaseModel):
    sender_wallet_id: uuid.UUID
    amount_minor: int = Field(
        strict=True,
        gt=0,
        le=MAX_BIGINT,
    )
    description: str | None = Field(
        default=None,
        max_length=500,
    )


class TransferRequest(BaseModel):
    sender_wallet_id: uuid.UUID
    receiver_wallet_id: uuid.UUID
    amount_minor: int = Field(
        strict=True,
        gt=0,
        le=MAX_BIGINT,
    )
    description: str | None = Field(
        default=None,
        max_length=500,
    )


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reference: str
    transaction_type: str
    status: str
    amount_minor: int
    currency: str
    sender_wallet_id: uuid.UUID | None
    receiver_wallet_id: uuid.UUID | None
    description: str | None
    created_at: datetime
    updated_at: datetime



from pydantic import BaseModel, Field, ConfigDict


class ReversalRequest(BaseModel):
    reason: str = Field(
        ...,
        min_length=1,
        max_length=400,
    )

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )
