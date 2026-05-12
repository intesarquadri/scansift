"""
test_store.py — Store profile, subscription management, and team management
"""
import pytest, uuid
from conftest import register_store, login, auth_headers


def make_store(client, plan="growth"):
    r, slug, email = register_store(client, plan=plan)
    data = r.get_json()
    return data["token"], slug, email, data["store"]["id"]


class TestStoreProfile:
    def test_get_profile(self, client):
        token, _, _, _ = make_store(client)
        r = client.get("/api/store/profile", headers=auth_headers(token))
        assert r.status_code == 200
        data = r.get_json()
        assert "store" in data
        assert "subscription" in data

    def test_get_profile_unauthenticated(self, client):
        r = client.get("/api/store/profile")
        assert r.status_code == 401

    def test_update_profile_owner(self, client):
        token, _, _, _ = make_store(client)
        r = client.patch("/api/store/profile", headers=auth_headers(token),
                         json={"name": "Updated Store Name", "phone": "+61400000000",
                               "address": "123 Main St", "timezone": "Australia/Sydney"})
        assert r.status_code == 200
        assert r.get_json()["store"]["name"] == "Updated Store Name"

    def test_update_profile_staff_forbidden(self, client):
        token, _, _, _ = make_store(client)
        staff_email = f"staff-{uuid.uuid4().hex[:6]}@example.com"
        client.post("/api/store/team", headers=auth_headers(token),
                    json={"email": staff_email, "password": "StaffPass1!", "role": "staff"})
        staff_token = login(client, staff_email, "StaffPass1!").get_json()["token"]
        r = client.patch("/api/store/profile", headers=auth_headers(staff_token),
                         json={"name": "Hacked Name"})
        assert r.status_code == 403

    def test_update_profile_manager_forbidden(self, client):
        token, _, _, _ = make_store(client)
        mgr_email = f"mgr-{uuid.uuid4().hex[:6]}@example.com"
        client.post("/api/store/team", headers=auth_headers(token),
                    json={"email": mgr_email, "password": "MgrPass1!", "role": "manager"})
        mgr_token = login(client, mgr_email, "MgrPass1!").get_json()["token"]
        r = client.patch("/api/store/profile", headers=auth_headers(mgr_token),
                         json={"name": "Manager Hack"})
        assert r.status_code == 403

    def test_update_profile_unauthenticated(self, client):
        r = client.patch("/api/store/profile", json={"name": "X"})
        assert r.status_code == 401


class TestSubscription:
    def test_get_subscription(self, client):
        token, _, _, _ = make_store(client, plan="starter")
        r = client.get("/api/store/subscription", headers=auth_headers(token))
        assert r.status_code == 200
        data = r.get_json()
        assert data["subscription"]["plan"] == "starter"
        assert "all_plans" in data["subscription"]
        assert "plan_details" in data["subscription"]

    def test_upgrade_plan_starter_to_growth(self, client):
        token, _, _, _ = make_store(client, plan="starter")
        r = client.post("/api/store/subscription/upgrade", headers=auth_headers(token),
                        json={"plan": "growth"})
        assert r.status_code == 200
        assert r.get_json()["subscription"]["plan"] == "growth"

    def test_upgrade_plan_to_enterprise(self, client):
        token, _, _, _ = make_store(client, plan="starter")
        r = client.post("/api/store/subscription/upgrade", headers=auth_headers(token),
                        json={"plan": "enterprise"})
        assert r.status_code == 200
        assert r.get_json()["subscription"]["plan"] == "enterprise"

    def test_upgrade_same_plan_rejected(self, client):
        token, _, _, _ = make_store(client, plan="growth")
        r = client.post("/api/store/subscription/upgrade", headers=auth_headers(token),
                        json={"plan": "growth"})
        assert r.status_code == 422

    def test_upgrade_invalid_plan(self, client):
        token, _, _, _ = make_store(client, plan="starter")
        r = client.post("/api/store/subscription/upgrade", headers=auth_headers(token),
                        json={"plan": "diamond"})
        assert r.status_code == 422

    def test_upgrade_staff_forbidden(self, client):
        token, _, _, _ = make_store(client, plan="starter")
        staff_email = f"staff-{uuid.uuid4().hex[:6]}@example.com"
        client.post("/api/store/team", headers=auth_headers(token),
                    json={"email": staff_email, "password": "StaffPass1!", "role": "staff"})
        staff_token = login(client, staff_email, "StaffPass1!").get_json()["token"]
        r = client.post("/api/store/subscription/upgrade", headers=auth_headers(staff_token),
                        json={"plan": "growth"})
        assert r.status_code == 403

    def test_upgrade_unauthenticated(self, client):
        r = client.post("/api/store/subscription/upgrade", json={"plan": "growth"})
        assert r.status_code == 401

    def test_get_invoices(self, client):
        token, _, _, _ = make_store(client, plan="growth")
        r = client.get("/api/store/invoices", headers=auth_headers(token))
        assert r.status_code == 200
        assert "invoices" in r.get_json()

    def test_get_invoices_staff_forbidden(self, client):
        token, _, _, _ = make_store(client, plan="growth")
        staff_email = f"staff-{uuid.uuid4().hex[:6]}@example.com"
        client.post("/api/store/team", headers=auth_headers(token),
                    json={"email": staff_email, "password": "StaffPass1!", "role": "staff"})
        staff_token = login(client, staff_email, "StaffPass1!").get_json()["token"]
        r = client.get("/api/store/invoices", headers=auth_headers(staff_token))
        assert r.status_code == 403


class TestTeamManagement:
    def test_list_team(self, client):
        token, _, _, _ = make_store(client)
        r = client.get("/api/store/team", headers=auth_headers(token))
        assert r.status_code == 200
        assert "users" in r.get_json()

    def test_invite_user_success(self, client):
        token, _, _, _ = make_store(client)
        email = f"newstaff-{uuid.uuid4().hex[:6]}@example.com"
        r = client.post("/api/store/team", headers=auth_headers(token),
                        json={"email": email, "password": "StaffPass1!", "role": "staff", "name": "New Staff"})
        assert r.status_code == 201
        data = r.get_json()
        assert data["user"]["role"] == "staff"
        assert data["user"]["email"] == email

    def test_invite_user_all_roles(self, client):
        for role in ("staff", "manager", "owner"):
            token, _, _, _ = make_store(client)
            email = f"{role}-{uuid.uuid4().hex[:6]}@example.com"
            r = client.post("/api/store/team", headers=auth_headers(token),
                            json={"email": email, "password": "Pass1234!", "role": role})
            assert r.status_code == 201

    def test_invite_user_invalid_role(self, client):
        token, _, _, _ = make_store(client)
        r = client.post("/api/store/team", headers=auth_headers(token),
                        json={"email": "x@x.com", "password": "Pass1234!", "role": "superuser"})
        assert r.status_code == 422

    def test_invite_user_password_too_short(self, client):
        token, _, _, _ = make_store(client)
        r = client.post("/api/store/team", headers=auth_headers(token),
                        json={"email": "x@x.com", "password": "short", "role": "staff"})
        assert r.status_code == 422

    def test_invite_user_missing_email(self, client):
        token, _, _, _ = make_store(client)
        r = client.post("/api/store/team", headers=auth_headers(token),
                        json={"password": "Pass1234!", "role": "staff"})
        assert r.status_code == 422

    def test_invite_user_duplicate_email(self, client):
        token, _, _, _ = make_store(client)
        email = f"dup-{uuid.uuid4().hex[:6]}@example.com"
        client.post("/api/store/team", headers=auth_headers(token),
                    json={"email": email, "password": "Pass1234!", "role": "staff"})
        r2 = client.post("/api/store/team", headers=auth_headers(token),
                         json={"email": email, "password": "Pass1234!", "role": "staff"})
        assert r2.status_code == 409

    def test_invite_user_starter_plan_limit(self, client):
        """Starter plan allows max 2 users; 3rd invite should fail."""
        token, _, _, _ = make_store(client, plan="starter")
        # Owner is user #1; add user #2
        e2 = f"u2-{uuid.uuid4().hex[:6]}@example.com"
        r2 = client.post("/api/store/team", headers=auth_headers(token),
                         json={"email": e2, "password": "Pass1234!", "role": "staff"})
        assert r2.status_code == 201
        # Try user #3 — should hit plan limit
        e3 = f"u3-{uuid.uuid4().hex[:6]}@example.com"
        r3 = client.post("/api/store/team", headers=auth_headers(token),
                         json={"email": e3, "password": "Pass1234!", "role": "staff"})
        assert r3.status_code == 409
        assert "USER_LIMIT_REACHED" in r3.get_json().get("code", "")

    def test_invite_user_staff_forbidden(self, client):
        token, _, _, _ = make_store(client)
        staff_email = f"staff-{uuid.uuid4().hex[:6]}@example.com"
        client.post("/api/store/team", headers=auth_headers(token),
                    json={"email": staff_email, "password": "StaffPass1!", "role": "staff"})
        staff_token = login(client, staff_email, "StaffPass1!").get_json()["token"]
        r = client.post("/api/store/team", headers=auth_headers(staff_token),
                        json={"email": "new@x.com", "password": "Pass1234!", "role": "staff"})
        assert r.status_code == 403

    def test_remove_user_success(self, client):
        token, _, _, _ = make_store(client)
        staff_email = f"staff-{uuid.uuid4().hex[:6]}@example.com"
        r_create = client.post("/api/store/team", headers=auth_headers(token),
                               json={"email": staff_email, "password": "StaffPass1!", "role": "staff"})
        user_id = r_create.get_json()["user"]["id"]
        r = client.delete(f"/api/store/team/{user_id}", headers=auth_headers(token))
        assert r.status_code == 200

    def test_remove_own_account_forbidden(self, client):
        r_reg, _, _, _ = make_store(client)
        token = r_reg
        # Re-register to get a fresh store with known owner user id
        r2, _, email = register_store(client, plan="growth")
        token2 = r2.get_json()["token"]
        owner_id = r2.get_json()["user"]["id"]
        r = client.delete(f"/api/store/team/{owner_id}", headers=auth_headers(token2))
        assert r.status_code == 400

    def test_list_team_staff_forbidden(self, client):
        token, _, _, _ = make_store(client)
        staff_email = f"staff-{uuid.uuid4().hex[:6]}@example.com"
        client.post("/api/store/team", headers=auth_headers(token),
                    json={"email": staff_email, "password": "StaffPass1!", "role": "staff"})
        staff_token = login(client, staff_email, "StaffPass1!").get_json()["token"]
        r = client.get("/api/store/team", headers=auth_headers(staff_token))
        assert r.status_code == 403

    def test_list_team_manager_allowed(self, client):
        token, _, _, _ = make_store(client)
        mgr_email = f"mgr-{uuid.uuid4().hex[:6]}@example.com"
        client.post("/api/store/team", headers=auth_headers(token),
                    json={"email": mgr_email, "password": "MgrPass1!", "role": "manager"})
        mgr_token = login(client, mgr_email, "MgrPass1!").get_json()["token"]
        r = client.get("/api/store/team", headers=auth_headers(mgr_token))
        assert r.status_code == 200
