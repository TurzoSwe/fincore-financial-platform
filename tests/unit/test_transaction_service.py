
import uuid
from types import SimpleNamespace

import pytest

from app.models.financial_transaction import FinancialTransaction
from app.models.ledger_entry import LedgerEntry
from app.models.wallet import Wallet
from app.services import transaction_service


class FakeDB:
    def __init__(self):
        self.added = []
        self.wallets = []
        self.committed = False
        self.rolled_back = False

    def add(self, obj):
        self.added.append(obj)

    def add_all(self, objects):
        self.added.extend(objects)

    async def execute(self, statement):
        rows = [
            (wallet.id, wallet.user_id)
            for wallet in self.wallets
        ]
        return SimpleNamespace(all=lambda: rows)

    async def flush(self):
        for obj in self.added:
            if isinstance(obj, FinancialTransaction) and obj.id is None:
                obj.id = uuid.uuid4()

    async def commit(self):
        self.committed = True

    async def rollback(self):
        self.rolled_back = True

    async def refresh(self, obj):
        return None


def make_wallet(
    user_id=None,
    currency="BDT",
    balance=10000,
    status="active",
    daily_limit=100000,
):
    return Wallet(
        id=uuid.uuid4(),
        user_id=user_id or uuid.uuid4(),
        currency=currency,
        status=status,
        ledger_balance_minor=balance,
        available_balance_minor=balance,
        daily_limit_minor=daily_limit,
    )


def prepare_service(monkeypatch, wallets, db=None):
    if db is not None:
        db.wallets = wallets

    async def fake_lock_wallets(db, wallet_ids):
        return {
            wallet.id: wallet
            for wallet in wallets
            if wallet.id in wallet_ids
        }

    async def fake_check_currency(*args, **kwargs):
        return None

    async def fake_check_daily_limit(*args, **kwargs):
        return None

    monkeypatch.setattr(
        transaction_service,
        "_lock_wallets",
        fake_lock_wallets,
    )

    monkeypatch.setattr(
        transaction_service,
        "_check_currency",
        fake_check_currency,
    )

    monkeypatch.setattr(
        transaction_service,
        "_check_daily_limit",
        fake_check_daily_limit,
    )


def get_ledger_entries(db):
    return [
        obj for obj in db.added
        if isinstance(obj, LedgerEntry)
    ]


def assert_ledger_balanced(entries):
    debits = sum(
        entry.amount_minor
        for entry in entries
        if entry.entry_type == "debit"
    )

    credits = sum(
        entry.amount_minor
        for entry in entries
        if entry.entry_type == "credit"
    )

    assert debits == credits
    assert len(entries) == 2


@pytest.mark.asyncio
async def test_deposit_updates_balance_and_ledger(monkeypatch):
    user_id = uuid.uuid4()
    receiver = make_wallet(user_id=user_id, balance=10000)
    db = FakeDB()

    prepare_service(monkeypatch, [receiver], db)

    transaction = await transaction_service.create_deposit(
        db=db,
        user_id=user_id,
        receiver_wallet_id=receiver.id,
        amount_minor=2500,
        description="Test deposit",
    )

    assert receiver.ledger_balance_minor == 12500
    assert receiver.available_balance_minor == 12500

    assert transaction.transaction_type == "deposit"
    assert transaction.status == "completed"
    assert transaction.amount_minor == 2500

    entries = get_ledger_entries(db)
    assert_ledger_balanced(entries)

    assert entries[0].transaction_id == transaction.id
    assert entries[1].transaction_id == transaction.id

    assert any(
        entry.account_code == "EXTERNAL_CLEARING"
        and entry.entry_type == "debit"
        for entry in entries
    )

    assert any(
        entry.wallet_id == receiver.id
        and entry.entry_type == "credit"
        for entry in entries
    )

    assert db.committed is True
    assert db.rolled_back is False


@pytest.mark.asyncio
async def test_withdrawal_updates_balance_and_ledger(monkeypatch):
    user_id = uuid.uuid4()
    sender = make_wallet(user_id=user_id, balance=10000)
    db = FakeDB()

    prepare_service(monkeypatch, [sender], db)

    transaction = await transaction_service.create_withdrawal(
        db=db,
        user_id=user_id,
        sender_wallet_id=sender.id,
        amount_minor=2500,
        description="Test withdrawal",
    )

    assert sender.ledger_balance_minor == 7500
    assert sender.available_balance_minor == 7500

    assert transaction.transaction_type == "withdrawal"
    assert transaction.status == "completed"
    assert transaction.amount_minor == 2500

    entries = get_ledger_entries(db)
    assert_ledger_balanced(entries)

    assert any(
        entry.wallet_id == sender.id
        and entry.entry_type == "debit"
        for entry in entries
    )

    assert any(
        entry.account_code == "EXTERNAL_CLEARING"
        and entry.entry_type == "credit"
        for entry in entries
    )

    assert db.committed is True
    assert db.rolled_back is False


@pytest.mark.asyncio
async def test_transfer_updates_both_wallets_and_ledger(monkeypatch):
    user_id = uuid.uuid4()
    sender = make_wallet(user_id=user_id, balance=10000)
    receiver = make_wallet(balance=2000)
    db = FakeDB()

    prepare_service(monkeypatch, [sender, receiver], db)

    transaction = await transaction_service.create_transfer(
        db=db,
        user_id=user_id,
        sender_wallet_id=sender.id,
        receiver_wallet_id=receiver.id,
        amount_minor=2500,
        description="Test transfer",
    )

    assert sender.ledger_balance_minor == 7500
    assert sender.available_balance_minor == 7500

    assert receiver.ledger_balance_minor == 4500
    assert receiver.available_balance_minor == 4500

    assert transaction.transaction_type == "transfer"
    assert transaction.status == "completed"
    assert transaction.amount_minor == 2500

    entries = get_ledger_entries(db)
    assert_ledger_balanced(entries)

    assert any(
        entry.wallet_id == sender.id
        and entry.entry_type == "debit"
        for entry in entries
    )

    assert any(
        entry.wallet_id == receiver.id
        and entry.entry_type == "credit"
        for entry in entries
    )

    assert db.committed is True
    assert db.rolled_back is False


@pytest.mark.asyncio
async def test_withdrawal_rejects_insufficient_balance(monkeypatch):
    user_id = uuid.uuid4()
    sender = make_wallet(user_id=user_id, balance=1000)
    db = FakeDB()

    prepare_service(monkeypatch, [sender])

    with pytest.raises(ValueError):
        await transaction_service.create_withdrawal(
            db=db,
            user_id=user_id,
            sender_wallet_id=sender.id,
            amount_minor=2000,
        )

    assert sender.ledger_balance_minor == 1000
    assert sender.available_balance_minor == 1000
    assert db.committed is False
    assert db.rolled_back is True
    assert get_ledger_entries(db) == []


@pytest.mark.asyncio
async def test_withdrawal_rejects_frozen_wallet(monkeypatch):
    user_id = uuid.uuid4()
    sender = make_wallet(
        user_id=user_id,
        balance=10000,
        status="frozen",
    )
    db = FakeDB()

    prepare_service(monkeypatch, [sender])

    with pytest.raises(ValueError):
        await transaction_service.create_withdrawal(
            db=db,
            user_id=user_id,
            sender_wallet_id=sender.id,
            amount_minor=1000,
        )

    assert sender.ledger_balance_minor == 10000
    assert db.committed is False
    assert db.rolled_back is True


@pytest.mark.asyncio
async def test_withdrawal_rejects_wallet_not_owned_by_user(monkeypatch):
    sender = make_wallet(balance=10000)
    another_user_id = uuid.uuid4()
    db = FakeDB()

    prepare_service(monkeypatch, [sender])

    with pytest.raises(ValueError):
        await transaction_service.create_withdrawal(
            db=db,
            user_id=another_user_id,
            sender_wallet_id=sender.id,
            amount_minor=1000,
        )

    assert sender.ledger_balance_minor == 10000
    assert db.committed is False
    assert db.rolled_back is True


@pytest.mark.asyncio
async def test_transfer_rejects_different_currencies(monkeypatch):
    user_id = uuid.uuid4()
    sender = make_wallet(user_id=user_id, currency="BDT")
    receiver = make_wallet(currency="USD")
    db = FakeDB()

    prepare_service(monkeypatch, [sender, receiver])

    with pytest.raises(ValueError):
        await transaction_service.create_transfer(
            db=db,
            user_id=user_id,
            sender_wallet_id=sender.id,
            receiver_wallet_id=receiver.id,
            amount_minor=1000,
        )

    assert sender.ledger_balance_minor == 10000
    assert receiver.ledger_balance_minor == 10000
    assert db.committed is False
    assert db.rolled_back is True


@pytest.mark.asyncio
async def test_deposit_rejects_zero_amount(monkeypatch):
    user_id = uuid.uuid4()
    receiver = make_wallet(user_id=user_id)
    db = FakeDB()

    prepare_service(monkeypatch, [receiver])

    with pytest.raises(ValueError):
        await transaction_service.create_deposit(
            db=db,
            user_id=user_id,
            receiver_wallet_id=receiver.id,
            amount_minor=0,
        )

    assert receiver.ledger_balance_minor == 10000
    assert db.committed is False
    assert db.rolled_back is True


@pytest.mark.asyncio
async def test_transfer_rejects_same_wallet():
    user_id = uuid.uuid4()
    wallet = make_wallet(user_id=user_id)
    db = FakeDB()

    with pytest.raises(ValueError):
        await transaction_service.create_transfer(
            db=db,
            user_id=user_id,
            sender_wallet_id=wallet.id,
            receiver_wallet_id=wallet.id,
            amount_minor=1000,
        )

    assert wallet.ledger_balance_minor == 10000
    assert db.committed is False
