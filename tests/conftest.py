"""Shared pytest fixtures for the payout-system test suite."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.database import Base, get_db
from app.models import User, Sale, SaleStatus, Withdrawal, WithdrawalStatus

# ---------------------------------------------------------------------------
# In-memory SQLite engine — uses StaticPool so all sessions share one
# connection and the in-memory database persists for the lifetime of the test.
# ---------------------------------------------------------------------------

test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def db_session():
    """Provide a clean database session for each test.

    Drops and recreates all tables before each test to guarantee full isolation.
    """
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    session = TestSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(scope="function")
def client(db_session):
    """Provide a TestClient with the get_db dependency overridden to use the test session."""

    def override_get_db():
        try:
            yield db_session
        finally:
            pass  # session lifecycle is managed by db_session fixture

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def test_user(db_session):
    """Create and return a test User with username='test_user' and balance=0."""
    user = User(username="test_user", balance=Decimal("0"))
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture(scope="function")
def test_sale(db_session, test_user):
    """Create and return a pending Sale of ₹40 linked to test_user."""
    sale = Sale(
        user_id=test_user.id,
        earnings=Decimal("40"),
        status=SaleStatus.pending,
        advance_paid=Decimal("0"),
    )
    db_session.add(sale)
    db_session.commit()
    db_session.refresh(sale)
    return sale
