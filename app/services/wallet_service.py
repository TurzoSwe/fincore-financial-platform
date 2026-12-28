
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.currency import Currency
from app.repositories import wallet_repository
from app.schemas.wallet import WalletCreate


async def create_wallet(
    db: AsyncSession,
    user_id: uuid.UUID,
    data: WalletCreate,
):
    # Check whether the currency exists.
    currency = await db.get(Currency, data.currency)

    if currency is None:
        raise ValueError("Unsupported currency code.")

    # Only active currencies can be used for new wallets.
    if not currency.is_active:
        raise ValueError("This currency is currently inactive.")

    try:
        return await wallet_repository.create_wallet(
            db,
            user_id,
            data,
        )

    except IntegrityError as exc:
        await db.rollback()
        raise ValueError(
            "A wallet for this currency already exists, "
            "or the database rejected the wallet data."
        ) from exc


async def get_user_wallets(
    db: AsyncSession,
    user_id: uuid.UUID,
):
    return await wallet_repository.get_user_wallets(db, user_id)


async def get_wallet(
    db: AsyncSession,
    wallet_id: uuid.UUID,
    user_id: uuid.UUID,
):
    return await wallet_repository.get_wallet(
        db,
        wallet_id,
        user_id,
    )


async def update_wallet_status(
    db,
    wallet,
    status: str,
):
    return await wallet_repository.update_wallet_status(
        db,
        wallet,
        status,
    )
