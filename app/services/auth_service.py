from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models.user import User
from app.schemas.auth import RegisterRequest


async def register_user(
    db: AsyncSession,
    data: RegisterRequest,
):
    user = User(
        name=data.name.strip(),
        email=str(data.email).strip().lower(),
        password_hash=hash_password(data.password),
    )

    db.add(user)

    try:
        await db.commit()
        await db.refresh(user)

    except IntegrityError as error:
        await db.rollback()

        error_text = str(error.orig).lower()
        sqlstate = getattr(error.orig, "sqlstate", None)
        is_email_unique_violation = (
            "uq_users_email" in error_text
            or "users_email_key" in error_text
            or "ix_users_email" in error_text
            or (sqlstate == "23505" and "email" in error_text)
            or ("unique" in error_text and "email" in error_text)
        )

        if is_email_unique_violation:
            raise ValueError("An account with this email already exists") from error

        raise

    return user


async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str,
):
    normalized_email = email.strip().lower()

    result = await db.execute(select(User).where(User.email == normalized_email))

    user = result.scalar_one_or_none()

    if user is None or user.password_hash is None:
        return None

    if not verify_password(password, user.password_hash):
        return None

    if not user.is_active:
        return None

    return user
