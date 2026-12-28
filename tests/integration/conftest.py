
import os
import uuid

import pytest
import pytest_asyncio
from dotenv import load_dotenv
from sqlalchemy import URL, delete, select, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.models.currency import Currency
from app.models.user import User
from app.models.wallet import Wallet
from app.models.financial_transaction import FinancialTransaction
from app.models.ledger_entry import LedgerEntry
from app.models.notification import Notification
from app.services.opening_balance_service import create_opening_balance


@pytest_asyncio.fixture
async def db_context():
    load_dotenv()

    database_name = os.getenv("DB_NAME")

    if database_name != "fincore_test_db":
        pytest.fail(
            "SAFETY STOP: Integration tests require "
            "DB_NAME=fincore_test_db."
        )

    database_url = URL.create(
        drivername="postgresql+asyncpg",
        username=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        database="fincore_test_db",
    )

    engine = create_async_engine(
        database_url,
        echo=False,
        pool_pre_ping=True,
    )

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with session_factory() as db:
        user_ids = []
        wallet_ids = []

        try:
            currency = await db.get(Currency, "BDT")

            if currency is None:
                currency = Currency(
                    code="BDT",
                    name="Bangladeshi Taka",
                    symbol="৳",
                    minor_unit=2,
                    is_active=True,
                )
                db.add(currency)
                await db.flush()

            sender_user = User(
                name="Integration Sender",
                email=f"sender_{uuid.uuid4().hex}@example.com",
                password_hash=None,
                is_active=True,
            )

            receiver_user = User(
                name="Integration Receiver",
                email=f"receiver_{uuid.uuid4().hex}@example.com",
                password_hash=None,
                is_active=True,
            )

            db.add_all([sender_user, receiver_user])
            await db.flush()

            sender = Wallet(
                user_id=sender_user.id,
                currency="BDT",
                status="active",
                ledger_balance_minor=0,
                available_balance_minor=0,
                daily_limit_minor=100000,
            )

            receiver = Wallet(
                user_id=receiver_user.id,
                currency="BDT",
                status="active",
                ledger_balance_minor=0,
                available_balance_minor=0,
                daily_limit_minor=100000,
            )

            db.add_all([sender, receiver])
            await db.commit()

            user_ids = [sender_user.id, receiver_user.id]
            wallet_ids = [sender.id, receiver.id]

            await create_opening_balance(
                db=db,
                wallet_id=sender.id,
                amount_minor=10000,
                source_reference=(
                    f"TEST-SEED-SENDER-{uuid.uuid4().hex}"
                ),
                reason="Integration test starting balance",
            )

            await create_opening_balance(
                db=db,
                wallet_id=receiver.id,
                amount_minor=2000,
                source_reference=(
                    f"TEST-SEED-RECEIVER-{uuid.uuid4().hex}"
                ),
                reason="Integration test starting balance",
            )

            await db.refresh(sender)
            await db.refresh(receiver)

            yield {
                "db": db,
                "session_factory": session_factory,
                "user": sender_user,
                "sender": sender,
                "receiver": receiver,
            }

        finally:
            await db.rollback()

            if wallet_ids:
                try:
                    await db.execute(
                        text(
                            "ALTER TABLE ledger_entries "
                            "DISABLE TRIGGER USER"
                        )
                    )

                    transactions_result = await db.execute(
                        select(FinancialTransaction.id).where(
                            (
                                FinancialTransaction.sender_wallet_id.in_(
                                    wallet_ids
                                )
                            )
                            | (
                                FinancialTransaction.receiver_wallet_id.in_(
                                    wallet_ids
                                )
                            )
                        )
                    )

                    transaction_ids = list(
                        transactions_result.scalars().all()
                    )

                    if transaction_ids:
                        reversal_result = await db.execute(
                            select(FinancialTransaction.id).where(
                                FinancialTransaction.reversal_of_transaction_id.in_(
                                    transaction_ids
                                )
                            )
                        )

                        reversal_ids = list(
                            reversal_result.scalars().all()
                        )

                        all_transaction_ids = (
                            transaction_ids + reversal_ids
                        )

                        await db.execute(
                            delete(Notification).where(
                                Notification.transaction_id.in_(
                                    all_transaction_ids
                                )
                            )
                        )

                        await db.execute(
                            delete(LedgerEntry).where(
                                LedgerEntry.transaction_id.in_(
                                    all_transaction_ids
                                )
                            )
                        )

                        if reversal_ids:
                            await db.execute(
                                delete(FinancialTransaction).where(
                                    FinancialTransaction.id.in_(
                                        reversal_ids
                                    )
                                )
                            )

                        await db.execute(
                            delete(FinancialTransaction).where(
                                FinancialTransaction.id.in_(
                                    transaction_ids
                                )
                            )
                        )

                    await db.execute(
                        delete(Wallet).where(
                            Wallet.id.in_(wallet_ids)
                        )
                    )

                    if user_ids:
                        await db.execute(
                            delete(User).where(
                                User.id.in_(user_ids)
                            )
                        )

                    await db.execute(
                        text(
                            "ALTER TABLE ledger_entries "
                            "ENABLE TRIGGER USER"
                        )
                    )

                    await db.commit()

                except Exception:
                    await db.rollback()
                    raise

    await engine.dispose()
