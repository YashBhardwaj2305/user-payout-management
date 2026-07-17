"""Sales API router — creates and lists sale records for a user."""

from typing import Annotated, List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.db.database import get_db
from app.models.sale import Sale, SaleStatus
from app.models.user import User
from app.schemas.sale import SaleCreate, SaleResponse

router = APIRouter(prefix="/sales", tags=["sales"])


@router.post("", status_code=201, response_model=SaleResponse)
def create_sale(
    body: SaleCreate,
    db: Annotated[Session, Depends(get_db)],
) -> SaleResponse:
    """Create a new pending sale for the given user."""
    user: User | None = db.query(User).filter(User.username == body.user_id).first()
    if user is None:
        raise NotFoundError("User not found")

    sale = Sale(
        user_id=user.id,
        earnings=body.amount,
        status=SaleStatus.pending,
    )
    db.add(sale)
    db.commit()
    db.refresh(sale)

    return SaleResponse.model_validate(sale)


@router.get("", status_code=200, response_model=List[SaleResponse])
def list_sales(
    user_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> List[SaleResponse]:
    """List all sales for a user. Pass user_id as a query param: /sales?user_id=john_doe"""
    user: User | None = db.query(User).filter(User.username == user_id).first()
    if user is None:
        raise NotFoundError("User not found")

    sales = db.query(Sale).filter(Sale.user_id == user.id).all()
    return [SaleResponse.model_validate(s) for s in sales]
