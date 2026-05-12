"""
test_auth.py — Authentication & registration use cases and edge cases
"""
import pytest
import uuid
from conftest import register_store, login, admin_login, auth_headers


class TestRegistration:
    def test_register_success(self, client):
        r, slug, email = register_store(client)
        assert r.status_code == 201
        data = r.get_json()
        assert "token" in data
        assert data["store"]["slug"] == slug
        assert data["user"]["role"] == "owner"
        assert data["subscription"]["plan"] == "starter"

    def test_register_all_plans(self, client):
        for plan in ("starter", "growth", "enterprise"):
            r, _, _ = register_store(client, plan=plan)
            assert r.status_code == 201
            assert r.get_json()["subscription"]["plan"] == plan

    def test_register_trial_days(self, client):
        r, _, _ = register_store(client)
        data = r.get_json()
        assert data["subscription"]["trial_days_remaining"] >= 13  # ~14 days

    def test_register_duplicate_slug(self, client):
        slug = f"dupslug-{uuid.uuid4().hex[:6]}"
        register_store(client, slug=slug, email=f"a-{uuid.uuid4().hex[:4]}@x.com")
        r2, _, _ = register_store(client, slug=slug, email=f"b-{uuid.uuid4().hex[:4]}@x.com")
        assert r2.status_code == 422
        assert "slug" in r2.get_json().get("fields", {})

    def test_register_missing_store_name(self, client):
        r = client.post("/api/auth/register", json={
            "slug": "noslug", "email": "x@x.com", "password": "Pass1234!"
        })
        assert r.status_code == 422
        assert "store_name" in r.get_json().get("fields", {})

    def test_register_invalid_slug_chars(self, client):
        r = client.post("/api/auth/register", json={
            "store_name": "X", "slug": "UPPER_CASE!!",
            "email": "x@x.com", "password": "Pass1234!"
        })
        assert r.status_code == 422
        assert "slug" in r.get_json().get("fields", {})

    def test_register_slug_too_short(self, client):
        r = client.post("/api/auth/register", json={
            "store_name": "X", "slug": "ab",
            "email": "x@x.com", "password": "Pass1234!"
        })
        assert r.status_code == 422

    def test_register_invalid_email(self, client):
        r = client.post("/api/auth/register", json={
            "store_name": "X", "slug": "validslug123",
            "email": "not-an-email", "password": "Pass1234!"
        })
        assert r.status_code == 422
        assert "email" in r.get_json().get("fields", {})

    def test_register_password_too_short(self, client):
        r = client.post("/api/auth/register", json={
            "store_name": "X", "slug": "validslug456",
            "email": "x@x.com", "password": "short"
        })
        assert r.status_code == 422
        assert "password" in r.get_json().get("fields", {})

    def test_register_invalid_plan(self, client):
        r = client.post("/api/auth/register", json={
            "store_name": "X", "slug": "plantest123",
            "email": "x@x.com", "password": "Pass1234!",
            "plan": "diamond"
        })
        assert r.status_code == 422
        assert "plan" in r.get_json().get("fields", {})

    def test_register_empty_body(self, client):
        r = client.post("/api/auth/register", json={})
        assert r.status_code == 422

    def test_register_no_json(self, client):
        r = client.post("/api/auth/register", data="not json",
                        content_type="text/plain")
        assert r.status_code == 422


class TestLogin:
    def test_login_success(self, client):
        _, _, email = register_store(client)
        r = login(client, email)
        assert r.status_code == 200
        data = r.get_json()
        assert "token" in data
        assert data["user"]["email"] == email

    def test_login_wrong_password(self, client):
        _, _, email = register_store(client)
        r = login(client, email, password="WrongPass999!")
        assert r.status_code == 401
        assert "error" in r.get_json()

    def test_login_unknown_email(self, client):
        r = login(client, "nobody@nowhere.com")
        assert r.status_code == 401

    def test_login_missing_email(self, client):
        r = client.post("/api/auth/login", json={"password": "Pass1234!"})
        assert r.status_code == 422

    def test_login_missing_password(self, client):
        r = client.post("/api/auth/login", json={"email": "x@x.com"})
        assert r.status_code == 422

    def test_login_empty_body(self, client):
        r = client.post("/api/auth/login", json={})
        assert r.status_code == 422

    def test_login_case_insensitive_email(self, client):
        _, _, email = register_store(client)
        r = login(client, email.upper())
        assert r.status_code == 200

    def test_login_returns_subscription_info(self, client):
        _, _, email = register_store(client)
        r = login(client, email)
        data = r.get_json()
        assert "subscription" in data
        assert "plan" in data["subscription"]
        assert "status" in data["subscription"]


class TestMe:
    def test_me_returns_user_and_store(self, client):
        r, _, email = register_store(client)
        token = r.get_json()["token"]
        r2 = client.get("/api/auth/me", headers=auth_headers(token))
        assert r2.status_code == 200
        data = r2.get_json()
        assert "user" in data
        assert "store" in data
        assert "subscription" in data

    def test_me_no_token(self, client):
        r = client.get("/api/auth/me")
        assert r.status_code == 401

    def test_me_invalid_token(self, client):
        r = client.get("/api/auth/me", headers=auth_headers("invalid.token.here"))
        assert r.status_code == 401

    def test_me_malformed_bearer(self, client):
        r = client.get("/api/auth/me", headers={"Authorization": "NotBearer abc"})
        assert r.status_code == 401

    def test_me_empty_bearer(self, client):
        r = client.get("/api/auth/me", headers={"Authorization": "Bearer "})
        assert r.status_code == 401


class TestAdminLogin:
    def test_admin_login_success(self, client):
        r = admin_login(client)
        assert r.status_code == 200
        data = r.get_json()
        assert "token" in data
        assert data["admin"]["email"] == "admin@scansift.io"

    def test_admin_login_wrong_password(self, client):
        r = client.post("/api/auth/admin/login",
                        json={"email": "admin@scansift.io", "password": "wrong"})
        assert r.status_code == 401

    def test_admin_login_wrong_email(self, client):
        r = client.post("/api/auth/admin/login",
                        json={"email": "notadmin@scansift.io", "password": "SuperAdmin123!"})
        assert r.status_code == 401

    def test_admin_token_cannot_access_store_routes(self, client):
        r = admin_login(client)
        token = r.get_json()["token"]
        r2 = client.get("/api/auth/me", headers=auth_headers(token))
        # store routes require type=store_user
        assert r2.status_code == 401

    def test_store_token_cannot_access_admin_routes(self, client):
        r, _, _ = register_store(client)
        token = r.get_json()["token"]
        r2 = client.get("/api/admin/stats", headers=auth_headers(token))
        assert r2.status_code == 403


class TestChangePassword:
    def test_change_password_success(self, client):
        r, _, email = register_store(client)
        token = r.get_json()["token"]
        r2 = client.post("/api/auth/change-password",
                         headers=auth_headers(token),
                         json={"current_password": "Password123!", "new_password": "NewPass456!"})
        assert r2.status_code == 200
        # Verify new password works
        r3 = login(client, email, password="NewPass456!")
        assert r3.status_code == 200

    def test_change_password_wrong_current(self, client):
        r, _, _ = register_store(client)
        token = r.get_json()["token"]
        r2 = client.post("/api/auth/change-password",
                         headers=auth_headers(token),
                         json={"current_password": "WrongOld!", "new_password": "NewPass456!"})
        assert r2.status_code == 401

    def test_change_password_too_short(self, client):
        r, _, _ = register_store(client)
        token = r.get_json()["token"]
        r2 = client.post("/api/auth/change-password",
                         headers=auth_headers(token),
                         json={"current_password": "Password123!", "new_password": "short"})
        assert r2.status_code == 422

    def test_change_password_missing_fields(self, client):
        r, _, _ = register_store(client)
        token = r.get_json()["token"]
        r2 = client.post("/api/auth/change-password",
                         headers=auth_headers(token),
                         json={"current_password": "Password123!"})
        assert r2.status_code == 422

    def test_change_password_unauthenticated(self, client):
        r = client.post("/api/auth/change-password",
                        json={"current_password": "Password123!", "new_password": "NewPass456!"})
        assert r.status_code == 401
