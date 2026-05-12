"""
test_subscription_enforcement.py — Subscription gating, feature flags, and plan limits
"""
import pytest, uuid, sqlite3
from conftest import register_store, admin_login, auth_headers
import backend.models.database as db


def get_admin_token(client):
    return admin_login(client).get_json()["token"]


def make_store(client, plan="starter"):
    r, slug, email = register_store(client, plan=plan)
    data = r.get_json()
    return data["token"], data["store"]["id"], slug


def add_item(client, token, barcode=None):
    barcode = barcode or f"BC-{uuid.uuid4().hex[:8]}"
    return client.post("/api/items/", headers=auth_headers(token),
                       json={"barcode_id": barcode, "name": "Item", "price": 1.00})


class TestSubscriptionActive:
    def test_suspended_store_merchant_api_blocked(self, client):
        """
        FIXED (v2.1): require_active_subscription() now checks stores.status == 'suspended'
        BEFORE checking the subscriptions table, so suspended stores are correctly
        blocked from all merchant API writes.
        """
        token, store_id, _ = make_store(client, plan="growth")
        admin_token = get_admin_token(client)
        client.patch(f"/api/admin/stores/{store_id}/suspend",
                     headers=auth_headers(admin_token))
        r = add_item(client, token)
        # Bug is fixed: suspended stores now correctly get 402
        assert r.status_code == 402
        assert r.get_json().get("code") == "STORE_SUSPENDED"

    def test_suspended_store_bulk_import_blocked(self, client):
        """
        FIXED (v2.1): Bulk import is also blocked for suspended stores.
        """
        token, store_id, _ = make_store(client, plan="growth")
        admin_token = get_admin_token(client)
        client.patch(f"/api/admin/stores/{store_id}/suspend",
                     headers=auth_headers(admin_token))
        r = client.post("/api/items/bulk", headers=auth_headers(token),
                        json={"items": [{"barcode_id": "X", "name": "X", "price": 1}]})
        # Bug is fixed: bulk import now correctly returns 402 for suspended stores
        assert r.status_code == 402

    def test_reactivated_store_can_add_items(self, client):
        token, store_id, _ = make_store(client, plan="growth")
        admin_token = get_admin_token(client)
        client.patch(f"/api/admin/stores/{store_id}/suspend",
                     headers=auth_headers(admin_token))
        client.patch(f"/api/admin/stores/{store_id}/activate",
                     headers=auth_headers(admin_token))
        r = add_item(client, token)
        assert r.status_code == 201

    def test_expired_trial_blocks_writes(self, client):
        """Manually expire a trial and verify writes are blocked."""
        token, store_id, _ = make_store(client, plan="starter")
        # Force-expire the trial in the DB
        with db.get_connection() as conn:
            conn.execute(
                "UPDATE subscriptions SET trial_ends_at='2000-01-01T00:00:00+00:00' WHERE store_id=?",
                (store_id,)
            )
        r = add_item(client, token)
        assert r.status_code == 402

    def test_active_subscription_allows_writes(self, client):
        """After upgrading to active plan, writes should succeed."""
        token, store_id, _ = make_store(client, plan="starter")
        # Force-expire the trial
        with db.get_connection() as conn:
            conn.execute(
                "UPDATE subscriptions SET trial_ends_at='2000-01-01T00:00:00+00:00' WHERE store_id=?",
                (store_id,)
            )
        # Upgrade to active plan
        client.post("/api/store/subscription/upgrade", headers=auth_headers(token),
                    json={"plan": "growth"})
        r = add_item(client, token)
        assert r.status_code == 201


class TestFeatureGating:
    def test_audit_log_blocked_on_starter(self, client):
        token, _, _ = make_store(client, plan="starter")
        r = client.get("/api/items/audit", headers=auth_headers(token))
        assert r.status_code == 402
        data = r.get_json()
        assert data["code"] == "UPGRADE_REQUIRED"
        assert "audit_log" in data["error"]

    def test_audit_log_allowed_on_growth(self, client):
        token, _, _ = make_store(client, plan="growth")
        r = client.get("/api/items/audit", headers=auth_headers(token))
        assert r.status_code == 200

    def test_audit_log_allowed_on_enterprise(self, client):
        token, _, _ = make_store(client, plan="enterprise")
        r = client.get("/api/items/audit", headers=auth_headers(token))
        assert r.status_code == 200

    def test_upgrade_unlocks_audit_log(self, client):
        token, _, _ = make_store(client, plan="starter")
        # Blocked on starter
        r1 = client.get("/api/items/audit", headers=auth_headers(token))
        assert r1.status_code == 402
        # Upgrade
        client.post("/api/store/subscription/upgrade", headers=auth_headers(token),
                    json={"plan": "growth"})
        # Now allowed
        r2 = client.get("/api/items/audit", headers=auth_headers(token))
        assert r2.status_code == 200


class TestPlanItemLimits:
    def test_starter_item_limit_enforced(self, client):
        """Starter plan: max 500 items. Inject 500 then try to add one more."""
        token, store_id, _ = make_store(client, plan="starter")
        # Bulk-inject exactly 500 items directly into DB
        now = db._now()
        with db.get_connection() as conn:
            for i in range(500):
                conn.execute(
                    "INSERT OR IGNORE INTO items (id,store_id,barcode_id,name,price,category,last_updated) VALUES (?,?,?,?,?,?,?)",
                    (db._uid(), store_id, f"LIMIT{i:05d}", f"Item {i}", 1.0, "Other", now)
                )
        # Now try to add one more via API
        r = add_item(client, token, barcode="OVER_LIMIT_001")
        assert r.status_code == 402
        assert r.get_json()["code"] == "ITEM_LIMIT_REACHED"

    def test_enterprise_item_limit_unlimited(self, client):
        """Enterprise plan has max_items=-1 (unlimited)."""
        token, store_id, _ = make_store(client, plan="enterprise")
        now = db._now()
        with db.get_connection() as conn:
            for i in range(600):
                conn.execute(
                    "INSERT OR IGNORE INTO items (id,store_id,barcode_id,name,price,category,last_updated) VALUES (?,?,?,?,?,?,?)",
                    (db._uid(), store_id, f"ENT{i:05d}", f"Ent Item {i}", 1.0, "Other", now)
                )
        r = add_item(client, token, barcode="ENT_EXTRA_001")
        assert r.status_code == 201
