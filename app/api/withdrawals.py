"""Withdrawals API router — initiates and fails user withdrawals."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.withdrawal import WithdrawalCreate, WithdrawalResponse
from app.services.payout_recovery import fail_withdrawal
from app.services.withdrawal import initiate_withdrawal

router = APIRouter(prefix="/withdrawals", tags=["withdrawals"])


@router.post("", status_code=201, response_model=WithdrawalResponse)
def create_withdrawal(
    body: WithdrawalCreate,
    db: Annotated[Session, Depends(get_db)],
) -> WithdrawalResponse:
    """Initiate a withdrawal for the given user against their full available balance."""
    withdrawal = initiate_withdrawal(db, body.user_id)
    return WithdrawalResponse.model_validate(withdrawal)


@router.post("/{withdrawal_id}/fail", status_code=200, response_model=WithdrawalResponse)
def fail_withdrawal_endpoint(
    withdrawal_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> WithdrawalResponse:
    """Mark a pending withdrawal as failed and restore the user's balance."""
    withdrawal = fail_withdrawal(db, withdrawal_id)
    return WithdrawalResponse.model_validate(withdrawal)
