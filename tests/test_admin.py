"""
test_admin.py — Super-admin platform management routes
"""
import pytest, uuid
from conftest import register_store, admin_login, auth_headers


def get_admin_token(client):
    return admin_login(client).get_json()["token"]


class TestAdminStats:
    def test_platform_stats(self, client):
        token = get_admin_token(client)
        r = client.get("/api/admin/stats", headers=auth_headers(token))
        assert r.status_code == 200
        data = r.get_json()
        assert "stores_total" in data
        assert "stores_active" in data
        assert "items_total" in data
        assert "mrr" in data
        assert "arr" in data

    def test_platform_stats_unauthenticated(self, client):
        r = client.get("/api/admin/stats")
        assert r.status_code == 401

    def test_platform_stats_store_token_rejected(self, client):
        r_reg, _, _ = register_store(client)
        store_token = r_reg.get_json()["token"]
        r = client.get("/api/admin/stats", headers=auth_headers(store_token))
        assert r.status_code == 403


class TestAdminStoreList:
    def test_list_stores(self, client):
        token = get_admin_token(client)
        r = client.get("/api/admin/stores", headers=auth_headers(token))
        assert r.status_code == 200
        assert "stores" in r.get_json()

    def test_list_stores_filter_by_status(self, client):
        token = get_admin_token(client)
        r = client.get("/api/admin/stores?status=trial", headers=auth_headers(token))
        assert r.status_code == 200

    def test_list_stores_pagination(self, client):
        token = get_admin_token(client)
        r = client.get("/api/admin/stores?limit=5&offset=0", headers=auth_headers(token))
        assert r.status_code == 200
        assert len(r.get_json()["stores"]) <= 5

    def test_list_stores_limit_capped_at_200(self, client):
        token = get_admin_token(client)
        r = client.get("/api/admin/stores?limit=9999", headers=auth_headers(token))
        assert r.status_code == 200

    def test_list_stores_unauthenticated(self, client):
        r = client.get("/api/admin/stores")
        assert r.status_code == 401


class TestAdminStoreDetail:
    def test_get_store_detail(self, client):
        r_reg, _, _ = register_store(client)
        store_id = r_reg.get_json()["store"]["id"]
        token = get_admin_token(client)
        r = client.get(f"/api/admin/stores/{store_id}", headers=auth_headers(token))
        assert r.status_code == 200
        data = r.get_json()
        assert "store" in data
        assert "subscription" in data
        assert "users" in data
        assert "invoices" in data

    def test_get_store_not_found(self, client):
        token = get_admin_token(client)
        r = client.get("/api/admin/stores/nonexistent-id-xyz", headers=auth_headers(token))
        assert r.status_code == 404

    def test_get_store_unauthenticated(self, client):
        r = client.get("/api/admin/stores/anyid")
        assert r.status_code == 401


class TestAdminSuspendActivate:
    def test_suspend_store(self, client):
        r_reg, _, _ = register_store(client)
        store_id = r_reg.get_json()["store"]["id"]
        token = get_admin_token(client)
        r = client.patch(f"/api/admin/stores/{store_id}/suspend",
                         headers=auth_headers(token))
        assert r.status_code == 200
        assert "suspended" in r.get_json()["message"].lower()

    def test_activate_store(self, client):
        r_reg, _, _ = register_store(client)
        store_id = r_reg.get_json()["store"]["id"]
        token = get_admin_token(client)
        client.patch(f"/api/admin/stores/{store_id}/suspend", headers=auth_headers(token))
        r = client.patch(f"/api/admin/stores/{store_id}/activate",
                         headers=auth_headers(token))
        assert r.status_code == 200
        assert "activated" in r.get_json()["message"].lower()

    def test_suspend_nonexistent_store(self, client):
        token = get_admin_token(client)
        r = client.patch("/api/admin/stores/nonexistent-xyz/suspend",
                         headers=auth_headers(token))
        assert r.status_code == 404

    def test_activate_nonexistent_store(self, client):
        token = get_admin_token(client)
        r = client.patch("/api/admin/stores/nonexistent-xyz/activate",
                         headers=auth_headers(token))
        assert r.status_code == 404

    def test_suspend_unauthenticated(self, client):
        r = client.patch("/api/admin/stores/anyid/suspend")
        assert r.status_code == 401


class TestAdminChangePlan:
    def test_change_plan_success(self, client):
        r_reg, _, _ = register_store(client, plan="starter")
        store_id = r_reg.get_json()["store"]["id"]
        token = get_admin_token(client)
        r = client.patch(f"/api/admin/stores/{store_id}/plan",
                         headers=auth_headers(token),
                         json={"plan": "enterprise"})
        assert r.status_code == 200
        assert r.get_json()["subscription"]["plan"] == "enterprise"

    def test_change_plan_invalid(self, client):
        r_reg, _, _ = register_store(client)
        store_id = r_reg.get_json()["store"]["id"]
        token = get_admin_token(client)
        r = client.patch(f"/api/admin/stores/{store_id}/plan",
                         headers=auth_headers(token),
                         json={"plan": "platinum"})
        assert r.status_code == 422

    def test_change_plan_nonexistent_store(self, client):
        token = get_admin_token(client)
        r = client.patch("/api/admin/stores/nonexistent-xyz/plan",
                         headers=auth_headers(token),
                         json={"plan": "growth"})
        assert r.status_code == 404

    def test_change_plan_unauthenticated(self, client):
        r = client.patch("/api/admin/stores/anyid/plan", json={"plan": "growth"})
        assert r.status_code == 401


class TestAdminPlans:
    def test_list_plans(self, client):
        token = get_admin_token(client)
        r = client.get("/api/admin/plans", headers=auth_headers(token))
        assert r.status_code == 200
        plans = r.get_json()["plans"]
        assert "starter" in plans
        assert "growth" in plans
        assert "enterprise" in plans

    def test_list_plans_unauthenticated(self, client):
        r = client.get("/api/admin/plans")
        assert r.status_code == 401
