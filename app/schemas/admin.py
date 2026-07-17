from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class ReconcileRequest(BaseModel):
    sale_id: str
    status: Literal["approved", "rejected"]


class ReconcileResponse(BaseModel):
    sale_id: str
    status: str
    final_payout: Decimal
    user_balance: Decimal
