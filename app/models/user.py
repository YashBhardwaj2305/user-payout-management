from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from uuid import uuid4

from sqlalchemy import DateTime, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid4())
    )
    username: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    balance: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=4), default=Decimal("0")
    )
    last_withdrawal_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )

    sales: Mapped[List["Sale"]] = relationship("Sale", back_populates="user")
    withdrawals: Mapped[List["Withdrawal"]] = relationship(
        "Withdrawal", back_populates="user"
    )
