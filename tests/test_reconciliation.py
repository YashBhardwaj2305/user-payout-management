"""Unit tests for reconciliation edge cases."""

from decimal import Decimal

import pytest

from app.models import Sale, SaleStatus


class TestReconciliation:
    def test_reconcile_approved_credits_remaining(self, client, db_session, test_user, test_sale):
        """Sale earnings=40, advance_paid=4, approve → balance increases by 36."""
        # Set up advance first
        test_sale.advance_paid = Decimal("4")
        test_user.balance = Decimal("4")
        db_session.commit()

        response = client.post(
            "/admin/reconcile",
            json={"sale_id": test_sale.id, "status": "approved"},
        )

        assert response.status_code == 200
        data = response.json()
        assert Decimal(str(data["final_payout"])) == Decimal("36")
        assert Decimal(str(data["user_balance"])) == Decimal("40")

        db_session.refresh(test_user)
        assert test_user.balance == Decimal("40")

    def test_reconcile_rejected_claws_back_advance(self, client, db_session, test_user, test_sale):
        """Sale earnings=40, advance_paid=4, reject → balance decreases by 4 (from 0 to -4)."""
        test_sale.advance_paid = Decimal("4")
        test_user.balance = Decimal("0")
        db_session.commit()

        response = client.post(
            "/admin/reconcile",
            json={"sale_id": test_sale.id, "status": "rejected"},
        )

        assert response.status_code == 200
        data = response.json()
        assert Decimal(str(data["user_balance"])) == Decimal("-4")

        db_session.refresh(test_user)
        assert test_user.balance == Decimal("-4")

    def test_reconcile_approved_zero_advance(self, client, db_session, test_user, test_sale):
        """advance_paid=0, approve → balance increases by full earnings (40)."""
        # test_sale already has advance_paid=0 and test_user balance=0 by default

        response = client.post(
            "/admin/reconcile",
            json={"sale_id": test_sale.id, "status": "approved"},
        )

        assert response.status_code == 200
        data = response.json()
        assert Decimal(str(data["final_payout"])) == Decimal("40")
        assert Decimal(str(data["user_balance"])) == Decimal("40")

        db_session.refresh(test_user)
        assert test_user.balance == Decimal("40")

    def test_reconcile_rejected_drives_negative_balance(self, client, db_session, test_user, test_sale):
        """User balance starts at 0, reject a sale with advance_paid=5 → balance becomes -5 (not clamped)."""
        test_sale.advance_paid = Decimal("5")
        test_user.balance = Decimal("0")
        db_session.commit()

        response = client.post(
            "/admin/reconcile",
            json={"sale_id": test_sale.id, "status": "rejected"},
        )

        assert response.status_code == 200
        data = response.json()
        assert Decimal(str(data["user_balance"])) == Decimal("-5")

        db_session.refresh(test_user)
        assert test_user.balance == Decimal("-5")

    def test_reconcile_already_approved_returns_409(self, client, db_session, test_sale):
        """Reconciling the same sale twice should return HTTP 409 on the second call."""
        client.post(
            "/admin/reconcile",
            json={"sale_id": test_sale.id, "status": "approved"},
        )

        response = client.post(
            "/admin/reconcile",
            json={"sale_id": test_sale.id, "status": "approved"},
        )

        assert response.status_code == 409

    def test_reconcile_sale_not_found_returns_404(self, client):
        """Reconciling a non-existent sale_id should return HTTP 404."""
        response = client.post(
            "/admin/reconcile",
            json={"sale_id": "00000000-0000-0000-0000-000000000000", "status": "approved"},
        )
        assert response.status_code == 404

    def test_reconcile_invalid_status_returns_422(self, client, db_session, test_sale):
        """Sending status='invalid' should return HTTP 422."""
        response = client.post(
            "/admin/reconcile",
            json={"sale_id": test_sale.id, "status": "invalid"},
        )
        assert response.status_code == 422
