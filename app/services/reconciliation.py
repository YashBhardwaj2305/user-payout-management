"""Reconciliation service.

Handles admin approval or rejection of a pending sale and applies the
corresponding balance adjustment to the sale's owner.
"""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.sale import Sale, SaleStatus
from app.schemas.admin import ReconcileResponse


def reconcile_sale(db: Session, sale_id: str, new_status: str) -> ReconcileResponse:
    """Approve or reject a pending sale and update the user's balance.

    Parameters
    ----------
    db:
        Active SQLAlchemy database session.
    sale_id:
        Primary key of the sale to reconcile.
    new_status:
        Either ``"approved"`` or ``"rejected"``.

    Returns
    -------
    ReconcileResponse
        Contains the sale id, resolved status, final payout amount, and the
        user's updated balance.

    Raises
    ------
    NotFoundError
        If no sale with the given ``sale_id`` exists.
    ConflictError
        If the sale's current status is not ``"pending"`` (i.e. it has already
        been reconciled).
    """
    # 1. Load sale; 404 if absent
    sale: Sale | None = db.query(Sale).filter(Sale.id == sale_id).first()
    if sale is None:
        raise NotFoundError("Sale not found")

    # 2. Guard: only pending sales may be reconciled
    if sale.status != SaleStatus.pending:
        raise ConflictError("Sale has already been reconciled")

    # 3. Resolve the owning user via the ORM relationship
    user = sale.user

    # 4 & 5. Apply the balance mutation and record the payout figure
    final_payout: Decimal
    if new_status == "approved":
        final_payout = sale.earnings - sale.advance_paid
        user.balance += final_payout
    else:  # "rejected"
        clawback = sale.advance_paid
        # Balance is allowed to go negative — this is intentional debt carry-forward
        user.balance -= clawback
        final_payout = -clawback

    # 6. Advance the sale's status
    sale.status = SaleStatus(new_status)

    # 7. Persist all mutations atomically
    db.commit()

    # 8. Return the reconciliation result
    return ReconcileResponse(
        sale_id=sale_id,
        status=new_status,
        final_payout=final_payout,
        user_balance=user.balance,
    )
