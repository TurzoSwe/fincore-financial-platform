import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.auth import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.wallet import Wallet
from app.schemas.wallet import (
    WalletCreate,
    WalletResponse,
    WalletStatusUpdate,
)
from app.services import wallet_service

router = APIRouter(prefix="/wallets", tags=["Wallets"])


@router.post(
    "/",
    response_model=WalletResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_wallet(
    data: WalletCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return await wallet_service.create_wallet(
            db,
            current_user.id,
            data,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.get("/", response_model=list[WalletResponse])
async def list_wallets(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await wallet_service.get_user_wallets(
        db,
        current_user.id,
    )


@router.get("/{wallet_id}", response_model=WalletResponse)
async def get_wallet(
    wallet_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    wallet = await wallet_service.get_wallet(
        db,
        wallet_id,
        current_user.id,
    )

    if wallet is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wallet not found",
        )

    return wallet


@router.patch("/{wallet_id}/status", response_model=WalletResponse)
async def change_wallet_status(
    wallet_id: uuid.UUID,
    data: WalletStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if data.status == "active" and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can unfreeze wallets.",
        )

    if current_user.role == "admin":
        wallet = await db.get(Wallet, wallet_id)
    else:
        wallet = await wallet_service.get_wallet(
            db,
            wallet_id,
            current_user.id,
        )

    if wallet is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wallet not found",
        )

    return await wallet_service.update_wallet_status(
        db,
        wallet,
        data.status,
    )
