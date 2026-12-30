from datetime import UTC
from datetime import datetime as RealDateTime

import pytest

import app.services.transaction_service as transaction_service


class FakeResult:
    def __init__(self, amount):
        self.amount = amount

    def scalar_one(self):
        return self.amount


class FakeDB:
    def __init__(self, already_spent=0):
        self.already_spent = already_spent
        self.statement = None

    async def execute(self, statement):
        self.statement = statement
        return FakeResult(self.already_spent)


class FrozenDateTime(RealDateTime):
    fixed_now = None

    @classmethod
    def now(cls, tz=None):
        return cls.fixed_now.astimezone(tz)


@pytest.mark.asyncio
async def test_daily_limit_uses_dhaka_day_before_midnight(monkeypatch):
    FrozenDateTime.fixed_now = RealDateTime(
        2026,
        12,
        21,
        23,
        59,
        59,
        tzinfo=transaction_service.DHAKA_TIMEZONE,
    )

    monkeypatch.setattr(
        transaction_service,
        "datetime",
        FrozenDateTime,
    )

    db = FakeDB()
    wallet = type(
        "Wallet",
        (),
        {
            "id": "test-wallet",
            "daily_limit_minor": 10000,
        },
    )()

    await transaction_service._check_daily_limit(
        db,
        wallet,
        1000,
    )

    params = db.statement.compile().params
    date_params = [
        value for value in params.values() if isinstance(value, RealDateTime)
    ]

    assert (
        RealDateTime(
            2026,
            12,
            20,
            18,
            0,
            tzinfo=UTC,
        )
        in date_params
    )

    assert (
        RealDateTime(
            2026,
            12,
            21,
            18,
            0,
            tzinfo=UTC,
        )
        in date_params
    )


@pytest.mark.asyncio
async def test_daily_limit_uses_new_dhaka_day_at_midnight(monkeypatch):
    FrozenDateTime.fixed_now = RealDateTime(
        2026,
        12,
        22,
        0,
        0,
        0,
        tzinfo=transaction_service.DHAKA_TIMEZONE,
    )

    monkeypatch.setattr(
        transaction_service,
        "datetime",
        FrozenDateTime,
    )

    db = FakeDB()
    wallet = type(
        "Wallet",
        (),
        {
            "id": "test-wallet",
            "daily_limit_minor": 10000,
        },
    )()

    await transaction_service._check_daily_limit(
        db,
        wallet,
        1000,
    )

    params = db.statement.compile().params
    date_params = [
        value for value in params.values() if isinstance(value, RealDateTime)
    ]

    assert (
        RealDateTime(
            2026,
            12,
            21,
            18,
            0,
            tzinfo=UTC,
        )
        in date_params
    )

    assert (
        RealDateTime(
            2026,
            12,
            22,
            18,
            0,
            tzinfo=UTC,
        )
        in date_params
    )


@pytest.mark.asyncio
async def test_daily_limit_rejects_excess_spending():
    db = FakeDB(already_spent=9000)

    wallet = type(
        "Wallet",
        (),
        {
            "id": "test-wallet",
            "daily_limit_minor": 10000,
        },
    )()

    with pytest.raises(
        ValueError,
        match="Daily transaction limit exceeded",
    ):
        await transaction_service._check_daily_limit(
            db,
            wallet,
            1001,
        )


@pytest.mark.asyncio
async def test_daily_limit_accepts_exact_limit():
    db = FakeDB(already_spent=9000)

    wallet = type(
        "Wallet",
        (),
        {
            "id": "test-wallet",
            "daily_limit_minor": 10000,
        },
    )()

    await transaction_service._check_daily_limit(
        db,
        wallet,
        1000,
    )
