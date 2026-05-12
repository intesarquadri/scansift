"""
test_health.py — Health endpoint and basic routing tests
"""
import pytest


class TestHealth:
    def test_health_returns_200(self, client):
        r = client.get("/api/health")
        assert r.status_code == 200

    def test_health_json_fields(self, client):
        r = client.get("/api/health")
        data = r.get_json()
        assert data["status"] == "ok"
        assert "service" in data
        assert "version" in data
        assert "scansift" in data["service"].lower()

    def test_404_returns_json(self, client):
        r = client.get("/api/nonexistent-endpoint-xyz")
        assert r.status_code == 404
        assert r.get_json()["error"] == "Not found"

    def test_method_not_allowed_returns_json(self, client):
        # DELETE on a GET-only endpoint
        r = client.delete("/api/health")
        assert r.status_code == 405
        assert "error" in r.get_json()

    def test_security_headers_present(self, client):
        r = client.get("/api/health")
        assert r.headers.get("X-Content-Type-Options") == "nosniff"
        assert r.headers.get("X-Frame-Options") == "DENY"
        assert r.headers.get("X-XSS-Protection") == "1; mode=block"
        assert "Content-Security-Policy" in r.headers

    def test_cors_preflight(self, client):
        r = client.options("/api/auth/login", headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        })
        assert r.status_code == 204
        assert "Access-Control-Allow-Origin" in r.headers
        assert "Access-Control-Allow-Methods" in r.headers
