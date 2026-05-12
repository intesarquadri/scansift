"""
test_new_features.py — Tests for improvements added in v2.1:
  - Password reset flow (forgot-password / reset-password)
  - Store suspension now blocks merchant API writes (bug fix)
  - Email system (send_welcome, send_password_reset, etc.) — mocked
  - Reset token unit tests
"""
import sys
sys.path.insert(0, "/home/ubuntu/scansift_improved")

from conftest import register_store, login, admin_login, auth_headers


# ── Password Reset Flow ───────────────────────────────────────────────────────

class TestPasswordReset:
    def test_forgot_password_valid_email(self, client):
        """Always returns 200 to prevent email enumeration."""
        resp, _, email = register_store(client)
        r = client.post("/api/auth/forgot-password", json={"email": email})
        assert r.status_code == 200
        assert "reset link" in r.get_json()["message"].lower()

    def test_forgot_password_unknown_email(self, client):
        """Unknown email still returns 200 (anti-enumeration)."""
        r = client.post("/api/auth/forgot-password",
                        json={"email": "nobody@nowhere.com"})
        assert r.status_code == 200

    def test_forgot_password_invalid_email_format(self, client):
        r = client.post("/api/auth/forgot-password", json={"email": "notanemail"})
        assert r.status_code == 200

    def test_forgot_password_missing_email(self, client):
        r = client.post("/api/auth/forgot-password", json={})
        assert r.status_code == 200

    def test_reset_password_invalid_token(self, client):
        r = client.post("/api/auth/reset-password",
                        json={"token": "badtoken", "new_password": "NewPass123!"})
        assert r.status_code == 400
        assert "invalid" in r.get_json()["error"].lower()

    def test_reset_password_short_password(self, client):
        r = client.post("/api/auth/reset-password",
                        json={"token": "anytoken", "new_password": "short"})
        assert r.status_code == 422

    def test_reset_password_missing_fields(self, client):
        r = client.post("/api/auth/reset-password", json={})
        assert r.status_code == 422

    def test_full_reset_flow(self, client):
        """Create token directly, use it to reset password, then login with new pw."""
        resp, _, email = register_store(client)
        assert resp.status_code == 201

        from backend.models.reset_tokens import create_reset_token
        from backend.models.database import user_get_by_email
        user = user_get_by_email(email)
        assert user is not None
        token = create_reset_token(email, user["store_id"])

        r = client.post("/api/auth/reset-password",
                        json={"token": token, "new_password": "BrandNew456!"})
        assert r.status_code == 200
        assert "reset successfully" in r.get_json()["message"].lower()

        r2 = client.post("/api/auth/login",
                         json={"email": email, "password": "BrandNew456!"})
        assert r2.status_code == 200
        assert "token" in r2.get_json()

    def test_reset_token_can_only_be_used_once(self, client):
        """Consuming a token invalidates it."""
        resp, _, email = register_store(client)
        from backend.models.reset_tokens import create_reset_token
        from backend.models.database import user_get_by_email
        user = user_get_by_email(email)
        token = create_reset_token(email, user["store_id"])

        r1 = client.post("/api/auth/reset-password",
                         json={"token": token, "new_password": "FirstReset1!"})
        assert r1.status_code == 200

        r2 = client.post("/api/auth/reset-password",
                         json={"token": token, "new_password": "SecondReset1!"})
        assert r2.status_code == 400


# ── Suspension Bug Fix ────────────────────────────────────────────────────────

class TestSuspensionBlocksMerchantWrites:
    def test_suspended_store_cannot_add_items(self, client):
        """After admin suspends a store, the owner cannot add items (bug fix)."""
        resp, _, email = register_store(client)
        assert resp.status_code == 201
        store_id = resp.get_json()["store"]["id"]
        token = resp.get_json()["token"]

        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "1234567890123", "name": "Test Item",
                              "price": 2.99, "category": "Test"})
        assert r.status_code == 201

        admin_resp = admin_login(client)
        admin_token = admin_resp.get_json()["token"]
        client.patch(f"/api/admin/stores/{store_id}/suspend",
                     headers=auth_headers(admin_token))

        r2 = client.post("/api/items/", headers=auth_headers(token),
                         json={"barcode_id": "9999999999999", "name": "Blocked Item",
                               "price": 1.99, "category": "Test"})
        assert r2.status_code == 402
        data = r2.get_json()
        assert data.get("code") == "STORE_SUSPENDED"

    def test_suspended_store_cannot_invite_team(self, client):
        """Suspended store owner cannot invite new team members."""
        resp, _, email = register_store(client)
        store_id = resp.get_json()["store"]["id"]
        token = resp.get_json()["token"]

        admin_resp = admin_login(client)
        admin_token = admin_resp.get_json()["token"]
        client.patch(f"/api/admin/stores/{store_id}/suspend",
                     headers=auth_headers(admin_token))

        r = client.post("/api/store/team", headers=auth_headers(token),
                        json={"email": "staff@test.com", "password": "Staff1234!",
                              "role": "staff"})
        assert r.status_code == 402

    def test_reactivated_store_can_write_again(self, client):
        """After admin reactivates a store, writes are allowed again."""
        resp, _, email = register_store(client)
        store_id = resp.get_json()["store"]["id"]
        token = resp.get_json()["token"]

        admin_resp = admin_login(client)
        admin_token = admin_resp.get_json()["token"]

        client.patch(f"/api/admin/stores/{store_id}/suspend",
                     headers=auth_headers(admin_token))
        client.patch(f"/api/admin/stores/{store_id}/activate",
                     headers=auth_headers(admin_token))

        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "1111111111111", "name": "Restored Item",
                              "price": 3.99, "category": "Test"})
        assert r.status_code == 201


# ── Email utility (unit tests, no SMTP) ──────────────────────────────────────

class TestEmailUtility:
    def test_email_disabled_returns_true(self, monkeypatch):
        import backend.utils.email as email_mod
        monkeypatch.setattr(email_mod, "_ENABLED", False)
        result = email_mod.send_email("test@test.com", "Subject", "<p>Body</p>")
        assert result is True

    def test_send_welcome_disabled(self, monkeypatch):
        import backend.utils.email as email_mod
        monkeypatch.setattr(email_mod, "_ENABLED", False)
        result = email_mod.send_welcome("owner@test.com", "My Store", "Alice", 14)
        assert result is True

    def test_send_trial_expiry_warning_disabled(self, monkeypatch):
        import backend.utils.email as email_mod
        monkeypatch.setattr(email_mod, "_ENABLED", False)
        result = email_mod.send_trial_expiry_warning("owner@test.com", "My Store", 7)
        assert result is True

    def test_send_password_reset_disabled(self, monkeypatch):
        import backend.utils.email as email_mod
        monkeypatch.setattr(email_mod, "_ENABLED", False)
        result = email_mod.send_password_reset("owner@test.com", "My Store", "tok123")
        assert result is True

    def test_send_store_suspended_disabled(self, monkeypatch):
        import backend.utils.email as email_mod
        monkeypatch.setattr(email_mod, "_ENABLED", False)
        result = email_mod.send_store_suspended("owner@test.com", "My Store")
        assert result is True

    def test_email_no_smtp_config_returns_false(self, monkeypatch):
        import backend.utils.email as email_mod
        monkeypatch.setattr(email_mod, "_ENABLED", True)
        monkeypatch.setattr(email_mod, "_SMTP_HOST", "")
        monkeypatch.setattr(email_mod, "_SMTP_USER", "")
        result = email_mod.send_email("test@test.com", "Subject", "<p>Body</p>")
        assert result is False

    def test_html_wrap_contains_brand(self):
        import backend.utils.email as email_mod
        html = email_mod._html_wrap("Test", "<p>Hello</p>")
        assert "Scansift" in html
        assert "Hello" in html


# ── Reset Token Unit Tests ────────────────────────────────────────────────────

class TestResetTokens:
    def test_create_and_consume_token(self):
        from backend.models.reset_tokens import create_reset_token, consume_reset_token
        token = create_reset_token("user@test.com", "store-123")
        result = consume_reset_token(token)
        assert result is not None
        assert result["email"] == "user@test.com"
        assert result["store_id"] == "store-123"

    def test_consumed_token_is_invalid(self):
        from backend.models.reset_tokens import create_reset_token, consume_reset_token
        token = create_reset_token("user@test.com", "store-123")
        consume_reset_token(token)
        result = consume_reset_token(token)
        assert result is None

    def test_invalid_token_returns_none(self):
        from backend.models.reset_tokens import consume_reset_token
        assert consume_reset_token("not-a-real-token") is None

    def test_expired_token_returns_none(self):
        from backend.models.reset_tokens import create_reset_token, consume_reset_token, _tokens
        from datetime import datetime, timezone, timedelta
        token = create_reset_token("user@test.com", "store-123")
        _tokens[token]["expires_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
        result = consume_reset_token(token)
        assert result is None

    def test_purge_expired(self):
        from backend.models.reset_tokens import create_reset_token, purge_expired, _tokens
        from datetime import datetime, timezone, timedelta
        token = create_reset_token("user@test.com", "store-123")
        _tokens[token]["expires_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
        purge_expired()
        assert token not in _tokens
