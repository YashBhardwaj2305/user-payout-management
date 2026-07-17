"""Seed the database with initial development data."""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.sale import Sale, SaleStatus
from app.models.user import User


def seed_database(db: Session) -> None:
    """Populate the database with seed data.

    This function is idempotent — calling it multiple times will not create
    duplicate records.  It checks for an existing ``john_doe`` user and
    returns immediately if one is found.
    """
    existing = db.query(User).filter(User.username == "john_doe").first()
    if existing:
        return

    user = User(username="john_doe", balance=Decimal("0"))
    db.add(user)
    db.flush()  # Flush to get the generated user.id before creating sales

    for _ in range(3):
        sale = Sale(
            user_id=user.id,
            earnings=Decimal("40"),
            status=SaleStatus.pending,
            advance_paid=Decimal("0"),
        )
        db.add(sale)

    db.commit()
