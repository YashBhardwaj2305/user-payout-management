"""Payouts API router — triggers advance payout for a user."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.payout import AdvancePayoutRequest, AdvancePayoutResponse
from app.services.advance_payout import run_advance_payout

router = APIRouter(prefix="/payouts", tags=["payouts"])


@router.post("/advance", status_code=200, response_model=AdvancePayoutResponse)
def advance_payout(
    body: AdvancePayoutRequest,
    db: Annotated[Session, Depends(get_db)],
) -> AdvancePayoutResponse:
    """Run the advance payout job for the given user."""
    return run_advance_payout(db, body.user_id)
