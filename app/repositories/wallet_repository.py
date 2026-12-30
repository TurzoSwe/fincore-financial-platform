import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.wallet import Wallet
from app.schemas.wallet import WalletCreate


async def create_wallet(
    db: AsyncSession,
    user_id: uuid.UUID,
    data: WalletCreate,
) -> Wallet:
    wallet = Wallet(
        user_id=user_id,
        currency=data.currency,
        daily_limit_minor=data.daily_limit_minor,
    )
    db.add(wallet)
    await db.commit()
    await db.refresh(wallet)
    return wallet


async def get_user_wallets(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> list[Wallet]:
    result = await db.execute(
        select(Wallet)
        .where(Wallet.user_id == user_id)
        .order_by(Wallet.created_at.desc())
    )
    return list(result.scalars().all())


async def get_wallet(
    db: AsyncSession,
    wallet_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Wallet | None:
    result = await db.execute(
        select(Wallet).where(
            Wallet.id == wallet_id,
            Wallet.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


async def update_wallet_status(
    db: AsyncSession,
    wallet: Wallet,
    status: str,
) -> Wallet:
    wallet.status = status
    await db.commit()
    await db.refresh(wallet)
    return wallet
