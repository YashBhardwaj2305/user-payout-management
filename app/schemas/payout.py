from decimal import Decimal

from pydantic import BaseModel


class AdvancePayoutRequest(BaseModel):
    user_id: str


class AdvancePayoutResponse(BaseModel):
    user_id: str
    sales_processed: int
    total_advance_credited: Decimal
