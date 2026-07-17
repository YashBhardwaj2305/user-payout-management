"""Unit tests for withdrawal edge cases."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.models import Withdrawal, WithdrawalStatus


class TestWithdrawals:
    def test_withdrawal_captures_full_balance(self, client, db_session, test_user):
        """User with balance=50 should have full amount withdrawn and balance zeroed."""
        test_user.balance = Decimal("50")
        db_session.commit()

        response = client.post("/withdrawals", json={"user_id": "test_user"})

        assert response.status_code == 201
        data = response.json()
        assert Decimal(str(data["amount"])) == Decimal("50")
        assert data["status"] == "pending"

        db_session.refresh(test_user)
        assert test_user.balance == Decimal("0")

    def test_withdrawal_zero_balance_returns_400(self, client, test_user):
        """User with balance=0 attempting withdrawal should get HTTP 400."""
        # test_user starts with balance=0
        response = client.post("/withdrawals", json={"user_id": "test_user"})
        assert response.status_code == 400

    def test_withdrawal_negative_balance_returns_400(self, client, db_session, test_user):
        """User with balance=-5 attempting withdrawal should get HTTP 400."""
        test_user.balance = Decimal("-5")
        db_session.commit()

        response = client.post("/withdrawals", json={"user_id": "test_user"})
        assert response.status_code == 400

    def test_withdrawal_within_24h_returns_429(self, client, db_session, test_user):
        """Two consecutive withdrawals without waiting 24 hours should fail on the second."""
        test_user.balance = Decimal("50")
        db_session.commit()

        # First withdrawal succeeds
        first = client.post("/withdrawals", json={"user_id": "test_user"})
        assert first.status_code == 201

        # Give the user some balance again (simulate receiving funds)
        db_session.refresh(test_user)
        test_user.balance = Decimal("50")
        db_session.commit()

        # Second withdrawal within 24h should be rejected
        second = client.post("/withdrawals", json={"user_id": "test_user"})
        assert second.status_code == 429

    def test_withdrawal_after_24h_allowed(self, client, db_session, test_user):
        """After 24-hour cooldown expires, a second withdrawal should succeed."""
        test_user.balance = Decimal("50")
        db_session.commit()

        first = client.post("/withdrawals", json={"user_id": "test_user"})
        assert first.status_code == 201

        # Wind the clock back so the last_withdrawal_at looks like 25 hours ago
        db_session.refresh(test_user)
        test_user.last_withdrawal_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=25)
        test_user.balance = Decimal("50")
        db_session.commit()

        second = client.post("/withdrawals", json={"user_id": "test_user"})
        assert second.status_code == 201

    def test_withdrawal_fail_restores_balance(self, client, db_session, test_user):
        """Failing a withdrawal should restore the user's balance to the withdrawn amount."""
        test_user.balance = Decimal("50")
        db_session.commit()

        w_resp = client.post("/withdrawals", json={"user_id": "test_user"})
        assert w_resp.status_code == 201
        withdrawal_id = w_resp.json()["id"]

        db_session.refresh(test_user)
        assert test_user.balance == Decimal("0")

        fail_resp = client.post(f"/withdrawals/{withdrawal_id}/fail")
        assert fail_resp.status_code == 200
        assert fail_resp.json()["status"] == "failed"

        db_session.refresh(test_user)
        assert test_user.balance == Decimal("50")

    def test_withdrawal_fail_resets_cooldown(self, client, db_session, test_user):
        """After failing a withdrawal, user can immediately withdraw again (cooldown bypassed)."""
        test_user.balance = Decimal("50")
        db_session.commit()

        # First withdrawal
        w_resp = client.post("/withdrawals", json={"user_id": "test_user"})
        assert w_resp.status_code == 201
        withdrawal_id = w_resp.json()["id"]

        # Fail it — this should clear last_withdrawal_at
        fail_resp = client.post(f"/withdrawals/{withdrawal_id}/fail")
        assert fail_resp.status_code == 200

        # Immediately try again — should succeed because cooldown was cleared
        db_session.refresh(test_user)
        assert test_user.balance == Decimal("50")

        second = client.post("/withdrawals", json={"user_id": "test_user"})
        assert second.status_code == 201

    def test_withdrawal_fail_already_failed_returns_409(self, client, db_session, test_user):
        """Attempting to fail a withdrawal that is already failed should return HTTP 409."""
        test_user.balance = Decimal("50")
        db_session.commit()

        w_resp = client.post("/withdrawals", json={"user_id": "test_user"})
        withdrawal_id = w_resp.json()["id"]

        # First fail — succeeds
        client.post(f"/withdrawals/{withdrawal_id}/fail")

        # Second fail — should conflict
        response = client.post(f"/withdrawals/{withdrawal_id}/fail")
        assert response.status_code == 409

    def test_withdrawal_user_not_found_returns_404(self, client):
        """Withdraw for a non-existent user should return HTTP 404."""
        response = client.post("/withdrawals", json={"user_id": "nobody"})
        assert response.status_code == 404
