"""Admin API router — reconciles sales (approve or reject)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.admin import ReconcileRequest, ReconcileResponse
from app.services.reconciliation import reconcile_sale

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/reconcile", status_code=200, response_model=ReconcileResponse)
def reconcile(
    body: ReconcileRequest,
    db: Annotated[Session, Depends(get_db)],
) -> ReconcileResponse:
    """Approve or reject a pending sale and update the user's balance."""
    return reconcile_sale(db, body.sale_id, body.status)
