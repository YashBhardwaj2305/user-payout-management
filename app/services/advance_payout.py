from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.sale import Sale, SaleStatus
from app.models.user import User
from app.schemas.payout import AdvancePayoutResponse


def run_advance_payout(db: Session, user_id: str) -> AdvancePayoutResponse:
    """
    Credits a 10% advance on each eligible pending sale for the given user.

    Eligible sales: status == 'pending' AND advance_paid == 0.
    The advance_paid == 0 filter is the idempotency guard — a second run
    finds no eligible sales and returns early with no side effects.

    Args:
        db: SQLAlchemy database session.
        user_id: The username of the user (the system uses username as identifier).

    Returns:
        AdvancePayoutResponse with count of sales processed and total amount credited.

    Raises:
        NotFoundError: If no user with the given username exists.
    """
    # Step 1: Look up the user by username
    user = db.query(User).filter(User.username == user_id).first()
    if user is None:
        raise NotFoundError("User not found")

    # Step 2: Query eligible sales
    eligible_sales = (
        db.query(Sale)
        .filter(
            Sale.user_id == user.id,
            Sale.status == SaleStatus.pending,
            Sale.advance_paid == Decimal("0"),
        )
        .all()
    )

    # Step 3: No eligible sales — return early
    if not eligible_sales:
        return AdvancePayoutResponse(
            user_id=user_id,
            sales_processed=0,
            total_advance_credited=Decimal("0"),
        )

    # Step 4: Credit 10% advance on each eligible sale
    total_advance = Decimal("0")
    for sale in eligible_sales:
        advance = sale.earnings * Decimal("0.10")
        sale.advance_paid = advance
        user.balance += advance
        total_advance += advance

    # Step 5: Commit all mutations atomically
    db.commit()

    # Step 6: Return result
    return AdvancePayoutResponse(
        user_id=user_id,
        sales_processed=len(eligible_sales),
        total_advance_credited=total_advance,
    )
