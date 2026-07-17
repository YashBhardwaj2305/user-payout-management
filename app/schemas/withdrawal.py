from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class WithdrawalCreate(BaseModel):
    user_id: str


class WithdrawalResponse(BaseModel):
    id: str
    user_id: str
    amount: Decimal
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
