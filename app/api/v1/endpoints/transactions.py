import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import require_admin
from app.api.v1.endpoints.auth import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.transaction import (
    DepositRequest,
    ReversalRequest,
    TransactionResponse,
    TransferRequest,
    WithdrawalRequest,
)
from app.services import reversal_service, transaction_service

router = APIRouter(
    prefix="/transactions",
    tags=["Transactions"],
)


def _handle_transaction_error(exc: ValueError):
    if isinstance(
        exc,
        transaction_service.IdempotencyConflictError,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    if isinstance(
        exc,
        transaction_service.WalletNotFoundError,
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=str(exc),
    )


def _validate_idempotency_header(idempotency_key: str | None):
    if idempotency_key is None:
        return

    if (
        not idempotency_key
        or not idempotency_key.strip()
        or len(idempotency_key) > 128
        or not idempotency_key.isprintable()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Idempotency-Key must contain 1 to 128 printable characters.",
        )


@router.post(
    "/deposit",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def deposit(
    data: DepositRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
    ),
):
    _validate_idempotency_header(idempotency_key)

    try:
        return await transaction_service.create_deposit(
            db=db,
            user_id=current_user.id,
            receiver_wallet_id=data.receiver_wallet_id,
            amount_minor=data.amount_minor,
            description=data.description,
            idempotency_key=idempotency_key,
        )
    except ValueError as exc:
        _handle_transaction_error(exc)


@router.post(
    "/withdraw",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def withdraw(
    data: WithdrawalRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
    ),
):
    _validate_idempotency_header(idempotency_key)

    try:
        return await transaction_service.create_withdrawal(
            db=db,
            user_id=current_user.id,
            sender_wallet_id=data.sender_wallet_id,
            amount_minor=data.amount_minor,
            description=data.description,
            idempotency_key=idempotency_key,
        )
    except ValueError as exc:
        _handle_transaction_error(exc)


@router.post(
    "/transfer",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def transfer(
    data: TransferRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
    ),
):
    _validate_idempotency_header(idempotency_key)

    try:
        return await transaction_service.create_transfer(
            db=db,
            user_id=current_user.id,
            sender_wallet_id=data.sender_wallet_id,
            receiver_wallet_id=data.receiver_wallet_id,
            amount_minor=data.amount_minor,
            description=data.description,
            idempotency_key=idempotency_key,
        )
    except ValueError as exc:
        _handle_transaction_error(exc)


@router.post(
    "/{transaction_id}/reverse",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def reverse_transaction(
    transaction_id: uuid.UUID,
    data: ReversalRequest,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    try:
        return await reversal_service.reverse_transaction(
            db=db,
            transaction_id=transaction_id,
            admin_user_id=current_admin.id,
            reason=data.reason,
        )

    except reversal_service.TransactionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except reversal_service.ReversalConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
