
import asyncio
import uuid

from celery import shared_task
from sqlalchemy import URL, select
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings

from app.models.user import User
from app.models.currency import Currency
from app.models.wallet import Wallet
from app.models.financial_transaction import FinancialTransaction
from app.models.notification import Notification


async def _process_notification(
    notification_id: uuid.UUID,
) -> str:

    database_url = URL.create(
        drivername="postgresql+asyncpg",
        username=settings.DB_USER,
        password=settings.DB_PASSWORD,
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        database=settings.DB_NAME,
    )

    engine = create_async_engine(
        database_url,
        echo=False,
        pool_pre_ping=True,
        pool_size=1,
        max_overflow=0,
    )

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    try:
        async with session_factory() as db:
            result = await db.execute(
                select(Notification)
                .where(Notification.id == notification_id)
                .with_for_update()
            )

            notification = result.scalar_one_or_none()

            if notification is None:
                return "not_found"

            if notification.delivery_status != "pending":
                return notification.delivery_status

            notification.delivery_status = "processed"

            await db.commit()

            return "processed"

    finally:
        await engine.dispose()


@shared_task(
    bind=True,
    name="app.tasks.notification_tasks.process_notification",
    max_retries=3,
    default_retry_delay=10,
)
def process_notification(self, notification_id: str) -> dict:
    try:
        notification_uuid = uuid.UUID(notification_id)

        result = asyncio.run(
            _process_notification(notification_uuid)
        )

        return {
            "status": result,
            "notification_id": notification_id,
        }

    except Exception as exc:
        raise self.retry(exc=exc)
