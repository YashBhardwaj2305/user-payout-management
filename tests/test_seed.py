"""Unit tests for seed data correctness and idempotency."""

from decimal import Decimal

from app.db.seed import seed_database
from app.models import Sale, SaleStatus, User


class TestSeed:
    def test_seed_creates_john_doe(self, db_session):
        """Calling seed_database should produce exactly one user with username='john_doe'."""
        seed_database(db_session)

        users = db_session.query(User).filter(User.username == "john_doe").all()
        assert len(users) == 1

    def test_seed_creates_three_sales(self, db_session):
        """Calling seed_database should create exactly 3 pending sales of ₹40 for john_doe."""
        seed_database(db_session)

        user = db_session.query(User).filter(User.username == "john_doe").one()
        sales = db_session.query(Sale).filter(Sale.user_id == user.id).all()

        assert len(sales) == 3
        assert all(s.earnings == Decimal("40") for s in sales)
        assert all(s.status == SaleStatus.pending for s in sales)

    def test_seed_is_idempotent(self, db_session):
        """Calling seed_database twice should NOT duplicate records."""
        seed_database(db_session)
        seed_database(db_session)

        users = db_session.query(User).filter(User.username == "john_doe").all()
        assert len(users) == 1

        user = users[0]
        sales = db_session.query(Sale).filter(Sale.user_id == user.id).all()
        assert len(sales) == 3
