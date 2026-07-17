"""Users API router — retrieves user balance information."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.db.database import get_db
from app.models.user import User
from app.schemas.user import BalanceResponse

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/{user_id}/balance", status_code=200, response_model=BalanceResponse)
def get_balance(
    user_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> BalanceResponse:
    """Retrieve the current balance for the given user."""
    user: User | None = db.query(User).filter(User.username == user_id).first()
    if user is None:
        raise NotFoundError("User not found")

    return BalanceResponse(user_id=user_id, balance=user.balance)
