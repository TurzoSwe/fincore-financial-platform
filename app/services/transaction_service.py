import hashlib
import json
import logging
import secrets
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.core.celery_app import celery_app
from app.models.currency import Currency
from app.models.wallet import Wallet
from app.models.financial_transaction import FinancialTransaction
from app.models.ledger_entry import LedgerEntry
from app.models.notification import Notification


logger = logging.getLogger(__name__)

MAX_BIGINT = 9_223_372_036_854_775_807
DHAKA_TIMEZONE = ZoneInfo("Asia/Dhaka")


class IdempotencyConflictError(ValueError):
    """Raised when an idempotency key is reused with a different request."""


def generate_reference():
    return f"FC-{secrets.token_hex(16).upper()}"


def _validate_amount(amount_minor):
    if not isinstance(amount_minor, int) or isinstance(amount_minor, bool):
        raise ValueError("Amount must be an integer.")

    if amount_minor <= 0 or amount_minor > MAX_BIGINT:
        raise ValueError("Amount is out of range.")


def _validate_idempotency_key(idempotency_key):
    if idempotency_key is None:
        return

    if (
        not isinstance(idempotency_key, str)
        or not idempotency_key
        or len(idempotency_key) > 128
        or not idempotency_key.isprintable()
    ):
        raise ValueError(
            "Idempotency-Key must contain 1 to 128 printable characters."
        )


def _build_request_hash(
    operation,
    user_id,
    sender_wallet_id,
    receiver_wallet_id,
    amount_minor,
    description,
):
    payload = {
        "operation": operation,
        "user_id": str(user_id),
        "sender_wallet_id": (
            str(sender_wallet_id) if sender_wallet_id is not None else None
        ),
        "receiver_wallet_id": (
            str(receiver_wallet_id)
            if receiver_wallet_id is not None
            else None
        ),
        "amount_minor": amount_minor,
        "description": description,
    }

    normalized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


async def _get_existing_idempotent_transaction(
    db,
    user_id,
    idempotency_key,
    request_hash,
):
    if idempotency_key is None:
        return None

    result = await db.execute(
        select(FinancialTransaction).where(
            FinancialTransaction.idempotency_owner_id == user_id,
            FinancialTransaction.idempotency_key == idempotency_key,
        )
    )

    existing = result.scalar_one_or_none()

    if existing is None:
        return None

    if existing.request_hash != request_hash:
        raise IdempotencyConflictError(
            "Idempotency key was already used with a different request."
        )

    return existing


async def _handle_idempotency_integrity_error(
    db,
    user_id,
    idempotency_key,
    request_hash,
    original_error,
):
    await db.rollback()

    if idempotency_key is None:
        raise original_error

    existing = await _get_existing_idempotent_transaction(
        db,
        user_id,
        idempotency_key,
        request_hash,
    )

    if existing is not None:
        return existing

    raise original_error


async def _lock_wallets(db, wallet_ids):
    result = await db.execute(
        select(Wallet)
        .where(Wallet.id.in_(wallet_ids))
        .order_by(Wallet.id)
        .with_for_update()
    )

    wallets = {
        wallet.id: wallet
        for wallet in result.scalars().all()
    }

    if len(wallets) != len(set(wallet_ids)):
        raise ValueError("One or more wallets were not found.")

    return wallets


async def _check_currency(db, currency_code):
    currency = await db.get(Currency, currency_code)

    if currency is None or not currency.is_active:
        raise ValueError("Currency is unavailable.")


def _check_balance_capacity(wallet, amount_minor):
    if (
        wallet.ledger_balance_minor > MAX_BIGINT - amount_minor
        or wallet.available_balance_minor > MAX_BIGINT - amount_minor
    ):
        raise ValueError("Transaction exceeds wallet balance limit.")


async def _check_daily_limit(db, wallet, amount_minor):
    """
    Calculate daily spending using Bangladesh local calendar days.
    Database timestamps are stored and compared in UTC.
    The daily limit resets at midnight Asia/Dhaka.
    """

    local_now = datetime.now(DHAKA_TIMEZONE)
    local_date = local_now.date()

    local_day_start = datetime.combine(
        local_date,
        time.min,
        tzinfo=DHAKA_TIMEZONE,
    )

    local_next_day_start = datetime.combine(
        local_date + timedelta(days=1),
        time.min,
        tzinfo=DHAKA_TIMEZONE,
    )

    day_start_utc = local_day_start.astimezone(timezone.utc)
    next_day_start_utc = local_next_day_start.astimezone(timezone.utc)

    result = await db.execute(
        select(
            func.coalesce(
                func.sum(FinancialTransaction.amount_minor),
                0,
            )
        ).where(
            FinancialTransaction.sender_wallet_id == wallet.id,
            FinancialTransaction.transaction_type.in_(
                ["withdrawal", "transfer"]
            ),
            FinancialTransaction.status == "completed",
            FinancialTransaction.created_at >= day_start_utc,
            FinancialTransaction.created_at < next_day_start_utc,
        )
    )

    already_spent = int(result.scalar_one())

    if already_spent + amount_minor > wallet.daily_limit_minor:
        raise ValueError("Daily transaction limit exceeded.")


async def _create_transaction_notifications(db, transaction):
    wallet_ids = [
        wallet_id
        for wallet_id in (
            transaction.sender_wallet_id,
            transaction.receiver_wallet_id,
        )
        if wallet_id is not None
    ]

    if not wallet_ids:
        return []

    result = await db.execute(
        select(Wallet.id, Wallet.user_id).where(
            Wallet.id.in_(wallet_ids)
        )
    )

    wallet_owners = {
        wallet_id: owner_id
        for wallet_id, owner_id in result.all()
    }

    amount_text = (
        f"{transaction.amount_minor} "
        f"{transaction.currency} minor units"
    )

    notifications = []

    if transaction.transaction_type == "deposit":
        receiver_user_id = wallet_owners[
            transaction.receiver_wallet_id
        ]

        notifications.append(
            Notification(
                user_id=receiver_user_id,
                transaction_id=transaction.id,
                notification_type="deposit",
                title="Deposit Completed",
                message=(
                    f"Your deposit of {amount_text} has been completed. "
                    f"Reference: {transaction.reference}"
                ),
            )
        )

    elif transaction.transaction_type == "withdrawal":
        sender_user_id = wallet_owners[
            transaction.sender_wallet_id
        ]

        notifications.append(
            Notification(
                user_id=sender_user_id,
                transaction_id=transaction.id,
                notification_type="withdrawal",
                title="Withdrawal Completed",
                message=(
                    f"Your withdrawal of {amount_text} has been completed. "
                    f"Reference: {transaction.reference}"
                ),
            )
        )

    elif transaction.transaction_type == "transfer":
        sender_user_id = wallet_owners[
            transaction.sender_wallet_id
        ]

        receiver_user_id = wallet_owners[
            transaction.receiver_wallet_id
        ]

        notifications.extend(
            [
                Notification(
                    user_id=sender_user_id,
                    transaction_id=transaction.id,
                    notification_type="transfer_sent",
                    title="Money Sent",
                    message=(
                        f"Your transfer of {amount_text} has been completed. "
                        f"Reference: {transaction.reference}"
                    ),
                ),
                Notification(
                    user_id=receiver_user_id,
                    transaction_id=transaction.id,
                    notification_type="transfer_received",
                    title="Money Received",
                    message=(
                        f"You received {amount_text}. "
                        f"Reference: {transaction.reference}"
                    ),
                ),
            ]
        )

    if notifications:
        db.add_all(notifications)
        await db.flush()

    return [notification.id for notification in notifications]


async def _save_transaction(db, transaction, entries):
    db.add(transaction)
    await db.flush()

    for entry in entries:
        entry.transaction_id = transaction.id

    db.add_all(entries)
    await db.flush()

    debit_total = sum(
        entry.amount_minor
        for entry in entries
        if entry.entry_type == "debit"
    )

    credit_total = sum(
        entry.amount_minor
        for entry in entries
        if entry.entry_type == "credit"
    )

    if debit_total != credit_total:
        raise ValueError("Ledger entries are not balanced.")

    transaction.status = "completed"

    notification_ids = await _create_transaction_notifications(
        db,
        transaction,
    )

    # Commit financial transaction and notifications first.
    await db.commit()
    await db.refresh(transaction)

    # Enqueue notification tasks after successful database commit.
    for notification_id in notification_ids:
        try:
            celery_app.send_task(
                "app.tasks.notification_tasks.process_notification",
                args=[str(notification_id)],
            )
        except Exception:
            logger.exception(
                "Could not enqueue notification task for notification_id=%s. "
                "The notification remains pending for later processing.",
                notification_id,
            )

    return transaction


async def _rollback_on_error(db, exc):
    await db.rollback()
    raise exc


async def create_deposit(
    db,
    user_id,
    receiver_wallet_id,
    amount_minor,
    description=None,
    idempotency_key=None,
):
    request_hash = None

    try:
        _validate_amount(amount_minor)
        _validate_idempotency_key(idempotency_key)

        if idempotency_key is not None:
            request_hash = _build_request_hash(
                operation="deposit",
                user_id=user_id,
                sender_wallet_id=None,
                receiver_wallet_id=receiver_wallet_id,
                amount_minor=amount_minor,
                description=description,
            )

            existing = await _get_existing_idempotent_transaction(
                db,
                user_id,
                idempotency_key,
                request_hash,
            )

            if existing is not None:
                return existing

        wallets = await _lock_wallets(db, [receiver_wallet_id])
        receiver = wallets[receiver_wallet_id]

        if receiver.user_id != user_id:
            raise ValueError("Wallet not found.")

        if receiver.status != "active":
            raise ValueError("Frozen wallets cannot receive deposits.")

        await _check_currency(db, receiver.currency)

        if idempotency_key is not None:
            existing = await _get_existing_idempotent_transaction(
                db,
                user_id,
                idempotency_key,
                request_hash,
            )

            if existing is not None:
                return existing

        _check_balance_capacity(receiver, amount_minor)

        receiver.ledger_balance_minor += amount_minor
        receiver.available_balance_minor += amount_minor

        transaction = FinancialTransaction(
            reference=generate_reference(),
            transaction_type="deposit",
            status="pending",
            amount_minor=amount_minor,
            currency=receiver.currency,
            receiver_wallet_id=receiver.id,
            description=description or "Demo deposit",
            idempotency_key=idempotency_key,
            idempotency_owner_id=(
                user_id if idempotency_key is not None else None
            ),
            request_hash=request_hash,
        )

        entries = [
            LedgerEntry(
                wallet_id=None,
                account_code="EXTERNAL_CLEARING",
                entry_type="debit",
                amount_minor=amount_minor,
                currency=receiver.currency,
            ),
            LedgerEntry(
                wallet_id=receiver.id,
                account_code=None,
                entry_type="credit",
                amount_minor=amount_minor,
                currency=receiver.currency,
            ),
        ]

        return await _save_transaction(db, transaction, entries)

    except IntegrityError as exc:
        return await _handle_idempotency_integrity_error(
            db,
            user_id,
            idempotency_key,
            request_hash,
            exc,
        )

    except Exception as exc:
        await _rollback_on_error(db, exc)


async def create_withdrawal(
    db,
    user_id,
    sender_wallet_id,
    amount_minor,
    description=None,
    idempotency_key=None,
):
    request_hash = None

    try:
        _validate_amount(amount_minor)
        _validate_idempotency_key(idempotency_key)

        if idempotency_key is not None:
            request_hash = _build_request_hash(
                operation="withdrawal",
                user_id=user_id,
                sender_wallet_id=sender_wallet_id,
                receiver_wallet_id=None,
                amount_minor=amount_minor,
                description=description,
            )

            existing = await _get_existing_idempotent_transaction(
                db,
                user_id,
                idempotency_key,
                request_hash,
            )

            if existing is not None:
                return existing

        wallets = await _lock_wallets(db, [sender_wallet_id])
        sender = wallets[sender_wallet_id]

        if sender.user_id != user_id:
            raise ValueError("Wallet not found.")

        if sender.status != "active":
            raise ValueError("Frozen wallets cannot make withdrawals.")

        if sender.available_balance_minor < amount_minor:
            raise ValueError("Insufficient wallet balance.")

        await _check_currency(db, sender.currency)
        await _check_daily_limit(db, sender, amount_minor)

        if idempotency_key is not None:
            existing = await _get_existing_idempotent_transaction(
                db,
                user_id,
                idempotency_key,
                request_hash,
            )

            if existing is not None:
                return existing

        sender.ledger_balance_minor -= amount_minor
        sender.available_balance_minor -= amount_minor

        transaction = FinancialTransaction(
            reference=generate_reference(),
            transaction_type="withdrawal",
            status="pending",
            amount_minor=amount_minor,
            currency=sender.currency,
            sender_wallet_id=sender.id,
            description=description,
            idempotency_key=idempotency_key,
            idempotency_owner_id=(
                user_id if idempotency_key is not None else None
            ),
            request_hash=request_hash,
        )

        entries = [
            LedgerEntry(
                wallet_id=sender.id,
                account_code=None,
                entry_type="debit",
                amount_minor=amount_minor,
                currency=sender.currency,
            ),
            LedgerEntry(
                wallet_id=None,
                account_code="EXTERNAL_CLEARING",
                entry_type="credit",
                amount_minor=amount_minor,
                currency=sender.currency,
            ),
        ]

        return await _save_transaction(db, transaction, entries)

    except IntegrityError as exc:
        return await _handle_idempotency_integrity_error(
            db,
            user_id,
            idempotency_key,
            request_hash,
            exc,
        )

    except Exception as exc:
        await _rollback_on_error(db, exc)


async def create_transfer(
    db,
    user_id,
    sender_wallet_id,
    receiver_wallet_id,
    amount_minor,
    description=None,
    idempotency_key=None,
):
    request_hash = None

    try:
        _validate_amount(amount_minor)
        _validate_idempotency_key(idempotency_key)

        if sender_wallet_id == receiver_wallet_id:
            raise ValueError(
                "Sender and receiver wallets must be different."
            )

        if idempotency_key is not None:
            request_hash = _build_request_hash(
                operation="transfer",
                user_id=user_id,
                sender_wallet_id=sender_wallet_id,
                receiver_wallet_id=receiver_wallet_id,
                amount_minor=amount_minor,
                description=description,
            )

            existing = await _get_existing_idempotent_transaction(
                db,
                user_id,
                idempotency_key,
                request_hash,
            )

            if existing is not None:
                return existing

        wallets = await _lock_wallets(
            db,
            [sender_wallet_id, receiver_wallet_id],
        )

        sender = wallets[sender_wallet_id]
        receiver = wallets[receiver_wallet_id]

        if sender.user_id != user_id:
            raise ValueError("Sender wallet not found.")

        if sender.status != "active" or receiver.status != "active":
            raise ValueError(
                "Frozen wallets cannot send or receive transfers."
            )

        if sender.currency != receiver.currency:
            raise ValueError(
                "Cross-currency transfers are not supported."
            )

        if sender.available_balance_minor < amount_minor:
            raise ValueError("Insufficient wallet balance.")

        await _check_currency(db, sender.currency)
        await _check_daily_limit(db, sender, amount_minor)

        if idempotency_key is not None:
            existing = await _get_existing_idempotent_transaction(
                db,
                user_id,
                idempotency_key,
                request_hash,
            )

            if existing is not None:
                return existing

        _check_balance_capacity(receiver, amount_minor)

        sender.ledger_balance_minor -= amount_minor
        sender.available_balance_minor -= amount_minor

        receiver.ledger_balance_minor += amount_minor
        receiver.available_balance_minor += amount_minor

        transaction = FinancialTransaction(
            reference=generate_reference(),
            transaction_type="transfer",
            status="pending",
            amount_minor=amount_minor,
            currency=sender.currency,
            sender_wallet_id=sender.id,
            receiver_wallet_id=receiver.id,
            description=description,
            idempotency_key=idempotency_key,
            idempotency_owner_id=(
                user_id if idempotency_key is not None else None
            ),
            request_hash=request_hash,
        )

        entries = [
            LedgerEntry(
                wallet_id=sender.id,
                account_code=None,
                entry_type="debit",
                amount_minor=amount_minor,
                currency=sender.currency,
            ),
            LedgerEntry(
                wallet_id=receiver.id,
                account_code=None,
                entry_type="credit",
                amount_minor=amount_minor,
                currency=sender.currency,
            ),
        ]

        return await _save_transaction(db, transaction, entries)

    except IntegrityError as exc:
        return await _handle_idempotency_integrity_error(
            db,
            user_id,
            idempotency_key,
            request_hash,
            exc,
        )

    except Exception as exc:
        await _rollback_on_error(db, exc)