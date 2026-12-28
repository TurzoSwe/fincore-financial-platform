from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate


async def create_user(db: AsyncSession, user_data: UserCreate):
    user = User(
        name=user_data.name,
        email=user_data.email,
    )

    db.add(user)
    await db.commit()
    await db.refresh(user)

    return user


async def get_users(db: AsyncSession, limit: int = 10):
    result = await db.execute(
        select(User)
        .where(User.is_active.is_(True))
        .order_by(User.created_at.desc())
        .limit(limit)
    )
    return result.scalars().all()


async def get_user(db: AsyncSession, user_id: UUID):
    result = await db.execute(
        select(User).where(User.id == user_id)
    )
    return result.scalar_one_or_none()


async def update_user(
    db: AsyncSession,
    user_id: UUID,
    user_data: UserUpdate,
):
    user = await get_user(db, user_id)

    if user is None or not user.is_active:
        return None

    update_data = user_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(user, field, value)

    await db.commit()
    await db.refresh(user)

    return user


async def delete_user(db: AsyncSession, user_id: UUID):
    user = await get_user(db, user_id)

    if user is None or not user.is_active:
        return None

    user.is_active = False

    await db.commit()
    await db.refresh(user)

    return user
