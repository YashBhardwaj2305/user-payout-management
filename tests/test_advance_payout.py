"""Unit tests for advance payout edge cases."""

from decimal import Decimal

import pytest

from app.models import Sale, SaleStatus


class TestAdvancePayout:
    def test_advance_payout_credits_ten_percent(self, client, db_session, test_user, test_sale):
        """User with 1 pending sale of ₹40: advance should credit ₹4.0, balance becomes ₹4.0."""
        response = client.post("/payouts/advance", json={"user_id": "test_user"})

        assert response.status_code == 200
        data = response.json()
        assert data["sales_processed"] == 1
        assert Decimal(str(data["total_advance_credited"])) == Decimal("4.0")

        db_session.refresh(test_sale)
        db_session.refresh(test_user)
        assert test_sale.advance_paid == Decimal("4.0")
        assert test_user.balance == Decimal("4.0")

    def test_advance_payout_idempotent(self, client, db_session, test_user, test_sale):
        """Running advance payout twice must not double the balance."""
        client.post("/payouts/advance", json={"user_id": "test_user"})
        response = client.post("/payouts/advance", json={"user_id": "test_user"})

        assert response.status_code == 200
        data = response.json()
        assert data["sales_processed"] == 0

        db_session.refresh(test_user)
        assert test_user.balance == Decimal("4.0")

    def test_advance_payout_no_eligible_sales(self, client, db_session, test_user, test_sale):
        """After reconciling the only sale, advance should report 0 sales processed."""
        # Reconcile the sale so no pending sales remain
        client.post(
            "/admin/reconcile",
            json={"sale_id": test_sale.id, "status": "approved"},
        )

        response = client.post("/payouts/advance", json={"user_id": "test_user"})

        assert response.status_code == 200
        data = response.json()
        assert data["sales_processed"] == 0
        assert Decimal(str(data["total_advance_credited"])) == Decimal("0")

    def test_advance_payout_user_not_found(self, client):
        """Non-existent user_id should return HTTP 404."""
        response = client.post("/payouts/advance", json={"user_id": "ghost_user"})
        assert response.status_code == 404

    def test_advance_payout_skips_already_advanced_sales(self, client, db_session, test_user, test_sale):
        """Only the sale with advance_paid == 0 should be advanced; the already-advanced one is skipped."""
        # Create a second sale and manually pre-mark its advance
        already_advanced = Sale(
            user_id=test_user.id,
            earnings=Decimal("100"),
            status=SaleStatus.pending,
            advance_paid=Decimal("10"),  # already advanced
        )
        db_session.add(already_advanced)
        db_session.commit()

        response = client.post("/payouts/advance", json={"user_id": "test_user"})

        assert response.status_code == 200
        data = response.json()
        # Only test_sale (₹40) was eligible; already_advanced is skipped
        assert data["sales_processed"] == 1
        assert Decimal(str(data["total_advance_credited"])) == Decimal("4.0")

        db_session.refresh(test_sale)
        db_session.refresh(already_advanced)
        assert test_sale.advance_paid == Decimal("4.0")
        assert already_advanced.advance_paid == Decimal("10")  # unchanged
