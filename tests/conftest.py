"""
conftest.py — shared fixtures for Scansift SaaS test suite
"""
import os, sys, pytest, tempfile, uuid

# Point imports at the app root
sys.path.insert(0, "/home/ubuntu/scansift_improved")


@pytest.fixture(scope="session")
def app():
    """Create a fresh test app with an isolated temp DB."""
    import backend.models.database as db_module

    # Use a temp DB so tests are isolated from any existing DB
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    db_module.DB_PATH = tmp.name
    # Also update the db_connection layer so get_connection() uses the temp DB
    import backend.models.db_connection as db_conn
    db_conn.DB_PATH = tmp.name

    from app import create_app
    application = create_app()
    application.config["TESTING"] = True
    application.config["JWT_SECRET"] = "test-secret-key-for-testing-only"

    # Initialise schema + seed data
    db_module.init_db()

    yield application

    os.unlink(tmp.name)


@pytest.fixture(scope="session")
def client(app):
    return app.test_client()


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """
    Reset the global rate-limiter hit table before every test so that
    rate-limit tests don't bleed into each other, and so that tests
    calling rate-limited endpoints (register, login) don't exhaust the
    window from a previous test.
    """
    import backend.utils.rate_limit as rl
    with rl._lock:
        rl._hits.clear()
    yield
    # (no teardown needed — cleared before next test)


# ── Auth helpers ──────────────────────────────────────────────────────────────

def register_store(client, store_name="Test Store", slug=None, email=None,
                   password="Password123!", plan="starter", owner_name="Test Owner"):
    slug  = slug  or f"teststore-{uuid.uuid4().hex[:8]}"
    email = email or f"owner-{uuid.uuid4().hex[:6]}@example.com"
    resp = client.post("/api/auth/register", json={
        "store_name": store_name, "slug": slug,
        "email": email, "password": password,
        "plan": plan, "owner_name": owner_name,
    })
    return resp, slug, email


def login(client, email, password="Password123!"):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def admin_login(client):
    return client.post("/api/auth/admin/login",
                       json={"email": "admin@scansift.io", "password": "SuperAdmin123!"})


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}
