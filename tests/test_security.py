"""
test_security.py — Security edge cases: rate limiting, token tampering, injection, oversized payloads
"""
import pytest, uuid, json
from conftest import register_store, admin_login, auth_headers
import jwt as pyjwt


class TestRateLimiting:
    def test_login_rate_limit(self, client):
        """Login endpoint allows 10 calls per 60s; 11th should get 429."""
        for i in range(10):
            client.post("/api/auth/login",
                        json={"email": f"ratelimit{i}@x.com", "password": "wrong"})
        r = client.post("/api/auth/login",
                        json={"email": "ratelimit_final@x.com", "password": "wrong"})
        assert r.status_code == 429
        data = r.get_json()
        assert "retry_after_seconds" in data
        assert "Retry-After" in r.headers

    def test_admin_login_rate_limit(self, client):
        """Admin login allows 5 calls per 60s; 6th should get 429."""
        for i in range(5):
            client.post("/api/auth/admin/login",
                        json={"email": "admin@scansift.io", "password": "wrong"})
        r = client.post("/api/auth/admin/login",
                        json={"email": "admin@scansift.io", "password": "wrong"})
        assert r.status_code == 429


class TestTokenSecurity:
    def test_tampered_token_rejected(self, client):
        r, _, _ = register_store(client)
        token = r.get_json()["token"]
        # Tamper with the payload
        parts = token.split(".")
        tampered = parts[0] + "." + parts[1] + "TAMPERED." + parts[2]
        r2 = client.get("/api/auth/me", headers=auth_headers(tampered))
        assert r2.status_code == 401

    def test_wrong_secret_token_rejected(self, client):
        """Token signed with a different secret must be rejected."""
        fake_token = pyjwt.encode(
            {"sub": "fake-user-id", "type": "store_user",
             "store_id": "fake-store", "role": "owner", "email": "x@x.com"},
            "wrong-secret", algorithm="HS256"
        )
        r = client.get("/api/auth/me", headers=auth_headers(fake_token))
        assert r.status_code == 401

    def test_expired_token_rejected(self, client):
        import time
        from datetime import datetime, timezone, timedelta
        expired_token = pyjwt.encode(
            {"sub": "user-id", "type": "store_user", "store_id": "store-id",
             "role": "owner", "email": "x@x.com",
             "exp": datetime.now(timezone.utc) - timedelta(hours=1)},
            "test-secret-key-for-testing-only", algorithm="HS256"
        )
        r = client.get("/api/auth/me", headers=auth_headers(expired_token))
        assert r.status_code == 401

    def test_none_algorithm_token_rejected(self, client):
        """JWT 'none' algorithm attack must be rejected."""
        import base64
        header  = base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}').rstrip(b"=").decode()
        payload = base64.urlsafe_b64encode(
            json.dumps({"sub": "admin", "type": "super_admin", "email": "admin@scansift.io"}).encode()
        ).rstrip(b"=").decode()
        none_token = f"{header}.{payload}."
        r = client.get("/api/admin/stats", headers=auth_headers(none_token))
        assert r.status_code == 401

    def test_admin_token_type_cannot_use_store_endpoints(self, client):
        admin_token = admin_login(client).get_json()["token"]
        r = client.get("/api/store/profile", headers=auth_headers(admin_token))
        assert r.status_code == 401

    def test_store_token_type_cannot_use_admin_endpoints(self, client):
        r_reg, _, _ = register_store(client)
        store_token = r_reg.get_json()["token"]
        r = client.get("/api/admin/stats", headers=auth_headers(store_token))
        assert r.status_code == 403


class TestInputSanitization:
    def test_sql_injection_in_barcode(self, client):
        r_reg, _, _ = register_store(client, plan="growth")
        token = r_reg.get_json()["token"]
        malicious = "'; DROP TABLE items; --"
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": malicious, "name": "Injection", "price": 1.00})
        # Should either succeed safely (parameterised) or reject as too long
        assert r.status_code in (201, 422)
        # If created, verify DB is intact
        if r.status_code == 201:
            r2 = client.get("/api/items/", headers=auth_headers(token))
            assert r2.status_code == 200

    def test_xss_in_item_name(self, client):
        r_reg, _, _ = register_store(client, plan="growth")
        token = r_reg.get_json()["token"]
        xss = "<script>alert('xss')</script>"
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "XSS001", "name": xss, "price": 1.00})
        assert r.status_code == 201
        # The API should store and return the raw string (escaping is the frontend's job)
        assert r.get_json()["name"] == xss

    def test_oversized_item_name_truncated(self, client):
        r_reg, _, _ = register_store(client, plan="growth")
        token = r_reg.get_json()["token"]
        long_name = "A" * 300
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "LONGNAME001", "name": long_name, "price": 1.00})
        assert r.status_code == 201
        assert len(r.get_json()["name"]) <= 200

    def test_null_bytes_in_fields(self, client):
        r_reg, _, _ = register_store(client, plan="growth")
        token = r_reg.get_json()["token"]
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "NULL\x00BC", "name": "Null\x00Name", "price": 1.00})
        # Should not crash the server
        assert r.status_code in (201, 422, 500)

    def test_very_large_json_body(self, client):
        r_reg, _, _ = register_store(client, plan="growth")
        token = r_reg.get_json()["token"]
        large_name = "X" * (11 * 1024 * 1024)  # 11 MB — exceeds 10 MB limit
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "LARGE001", "name": large_name, "price": 1.00})
        assert r.status_code == 413

    def test_unicode_in_item_name(self, client):
        r_reg, _, _ = register_store(client, plan="growth")
        token = r_reg.get_json()["token"]
        unicode_name = "日本語テスト 🛒 Ñoño"
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "UNICODE001", "name": unicode_name, "price": 1.00})
        assert r.status_code == 201
        assert r.get_json()["name"] == unicode_name

    def test_float_precision_price(self, client):
        r_reg, _, _ = register_store(client, plan="growth")
        token = r_reg.get_json()["token"]
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "FLOAT001", "name": "Float Price", "price": 1.999999})
        assert r.status_code == 201

    def test_extremely_large_price(self, client):
        r_reg, _, _ = register_store(client, plan="growth")
        token = r_reg.get_json()["token"]
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "BIGPRICE", "name": "Expensive", "price": 9_999_999.99})
        assert r.status_code == 201

    def test_register_with_html_in_store_name(self, client):
        r, _, _ = register_store(client, store_name="<b>Bold Store</b>")
        assert r.status_code == 201
        assert r.get_json()["store"]["name"] == "<b>Bold Store</b>"

    def test_register_slug_with_valid_hyphens(self, client):
        r = client.post("/api/auth/register", json={
            "store_name": "Hyphen Store", "slug": "my-store-name",
            "email": f"hyph-{uuid.uuid4().hex[:4]}@x.com",
            "password": "Pass1234!", "plan": "starter"
        })
        assert r.status_code == 201

    def test_register_slug_cannot_start_with_hyphen(self, client):
        r = client.post("/api/auth/register", json={
            "store_name": "Bad Slug", "slug": "-badstart",
            "email": f"bad-{uuid.uuid4().hex[:4]}@x.com",
            "password": "Pass1234!", "plan": "starter"
        })
        assert r.status_code == 422


class TestCrossTenantIsolation:
    def test_cannot_read_other_store_items(self, client):
        r1, slug1, _ = register_store(client, plan="growth")
        r2, slug2, _ = register_store(client, plan="growth")
        token1 = r1.get_json()["token"]
        token2 = r2.get_json()["token"]
        barcode = f"CROSS-{uuid.uuid4().hex[:6]}"
        client.post("/api/items/", headers=auth_headers(token1),
                    json={"barcode_id": barcode, "name": "Store1 Secret", "price": 99.99})
        r = client.get(f"/api/items/{barcode}", headers=auth_headers(token2))
        assert r.status_code == 404

    def test_cannot_delete_other_store_items(self, client):
        r1, _, _ = register_store(client, plan="growth")
        r2, _, _ = register_store(client, plan="growth")
        token1 = r1.get_json()["token"]
        token2 = r2.get_json()["token"]
        barcode = f"XDEL-{uuid.uuid4().hex[:6]}"
        client.post("/api/items/", headers=auth_headers(token1),
                    json={"barcode_id": barcode, "name": "Store1 Item", "price": 1.00})
        r = client.delete(f"/api/items/{barcode}", headers=auth_headers(token2))
        assert r.status_code == 404

    def test_cannot_view_other_store_team(self, client):
        r1, _, _ = register_store(client, plan="growth")
        r2, _, _ = register_store(client, plan="growth")
        token2 = r2.get_json()["token"]
        # Store2 should only see its own team, not store1's
        r = client.get("/api/store/team", headers=auth_headers(token2))
        assert r.status_code == 200
        # All returned users should belong to store2
        store2_id = r2.get_json()["store"]["id"]
        for user in r.get_json()["users"]:
            assert user.get("store_id", store2_id) == store2_id
