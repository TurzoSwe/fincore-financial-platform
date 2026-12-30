from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories import user_repository
from app.schemas.user import UserCreate, UserUpdate


async def create_user(db: AsyncSession, user: UserCreate):
    return await user_repository.create_user(db, user)


async def get_users(db: AsyncSession, limit: int = 10):
    return await user_repository.get_users(db, limit)


async def get_user(db: AsyncSession, user_id: UUID):
    return await user_repository.get_user(db, user_id)


async def update_user(
    db: AsyncSession,
    user_id: UUID,
    user_update: UserUpdate,
):
    return await user_repository.update_user(db, user_id, user_update)


async def delete_user(db: AsyncSession, user_id: UUID):
    return await user_repository.delete_user(db, user_id)
