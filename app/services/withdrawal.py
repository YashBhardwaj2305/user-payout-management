"""Withdrawal service — initiates a user withdrawal against their full available balance."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import (
    InsufficientBalanceError,
    NotFoundError,
    WithdrawalCooldownError,
)
from app.models.user import User
from app.models.withdrawal import Withdrawal, WithdrawalStatus


def initiate_withdrawal(db: Session, user_id: str) -> Withdrawal:
    """Initiate a withdrawal for the given user.

    Algorithm:
    1. Query User by username == user_id; raise NotFoundError if absent.
    2. If user.balance <= 0: raise InsufficientBalanceError.
    3. now = datetime.utcnow()
    4. If last_withdrawal_at is set and elapsed < 24h: raise WithdrawalCooldownError.
    5. Capture amount = user.balance, zero out balance, record timestamp.
    6. Create a pending Withdrawal record and persist it.
    7. Return the refreshed withdrawal.
    """
    user: User | None = db.query(User).filter(User.username == user_id).first()
    if user is None:
        raise NotFoundError("User not found")

    if user.balance <= 0:
        raise InsufficientBalanceError("Insufficient balance to withdraw")

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    if user.last_withdrawal_at is not None:
        elapsed = now - user.last_withdrawal_at
        if elapsed < timedelta(hours=24):
            raise WithdrawalCooldownError(
                "Withdrawal not allowed within 24 hours of last withdrawal"
            )

    amount = user.balance
    user.balance = Decimal("0")
    user.last_withdrawal_at = now

    withdrawal = Withdrawal(
        user_id=user.id,
        amount=amount,
        status=WithdrawalStatus.pending,
    )
    db.add(withdrawal)
    db.commit()
    db.refresh(withdrawal)

    return withdrawal
