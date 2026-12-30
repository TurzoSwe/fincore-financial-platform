from types import SimpleNamespace

import pytest

from app.services.transaction_service import (
    MAX_BIGINT,
    _check_balance_capacity,
    _validate_amount,
)


@pytest.mark.parametrize(
    "amount",
    [
        0,
        -1,
        -100,
        1.5,
        10.5,
        "100",
        True,
        False,
        None,
        MAX_BIGINT + 1,
    ],
)
def test_validate_amount_rejects_invalid_amounts(amount):
    with pytest.raises(ValueError):
        _validate_amount(amount)


@pytest.mark.parametrize(
    "amount",
    [
        1,
        100,
        10000,
        MAX_BIGINT,
    ],
)
def test_validate_amount_accepts_valid_amounts(amount):
    _validate_amount(amount)


def test_balance_capacity_accepts_amount_within_limit():
    wallet = SimpleNamespace(
        ledger_balance_minor=1000,
        available_balance_minor=1000,
    )

    _check_balance_capacity(wallet, 500)


def test_balance_capacity_rejects_ledger_overflow():
    wallet = SimpleNamespace(
        ledger_balance_minor=MAX_BIGINT - 100,
        available_balance_minor=1000,
    )

    with pytest.raises(ValueError):
        _check_balance_capacity(wallet, 101)


def test_balance_capacity_rejects_available_balance_overflow():
    wallet = SimpleNamespace(
        ledger_balance_minor=1000,
        available_balance_minor=MAX_BIGINT - 100,
    )

    with pytest.raises(ValueError):
        _check_balance_capacity(wallet, 101)


def test_balance_capacity_accepts_exact_maximum():
    wallet = SimpleNamespace(
        ledger_balance_minor=MAX_BIGINT - 100,
        available_balance_minor=MAX_BIGINT - 100,
    )

    _check_balance_capacity(wallet, 100)
