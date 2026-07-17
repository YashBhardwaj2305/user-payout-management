from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class SaleCreate(BaseModel):
    user_id: str
    amount: Decimal = Field(gt=0)
    metadata: Optional[dict] = None


class SaleResponse(BaseModel):
    id: str
    user_id: str
    earnings: Decimal
    advance_paid: Decimal
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
