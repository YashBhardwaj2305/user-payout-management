"""Payout recovery service — marks a pending withdrawal as failed and refunds the user."""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.withdrawal import Withdrawal, WithdrawalStatus


def fail_withdrawal(db: Session, withdrawal_id: str) -> Withdrawal:
    """Mark a pending withdrawal as failed and restore the user's balance.

    Algorithm:
    1. Query Withdrawal by id == withdrawal_id; raise NotFoundError if absent.
    2. If status != pending: raise ConflictError.
    3. Set status to failed.
    4. Credit withdrawal.amount back to the user's balance.
    5. Clear user.last_withdrawal_at so the 24-hour cooldown is bypassed.
    6. Commit and return the withdrawal.
    """
    withdrawal: Withdrawal | None = (
        db.query(Withdrawal).filter(Withdrawal.id == withdrawal_id).first()
    )
    if withdrawal is None:
        raise NotFoundError("Withdrawal not found")

    if withdrawal.status != WithdrawalStatus.pending:
        raise ConflictError("Only pending withdrawals can be marked as failed")

    withdrawal.status = WithdrawalStatus.failed
    withdrawal.user.balance += withdrawal.amount
    withdrawal.user.last_withdrawal_at = None

    db.commit()

    return withdrawal
