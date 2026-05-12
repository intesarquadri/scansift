"""
Scansift SaaS — Database Model
Multi-tenant SQLite schema:
  stores        — each grocery store is a tenant
  store_users   — staff/owners per store
  items         — products scoped to a store
  subscriptions — plan + billing per store
  invoices      — billing history
  audit_log     — price change history per store
"""

import hashlib, os, secrets, uuid
from datetime import datetime, timezone, timedelta
from backend.models.db_connection import get_connection, DB_BACKEND, DB_PATH

HASH_ITERATIONS = 260_000

# ── Plans ─────────────────────────────────────────────────────────────────────
PLANS = {
    "starter": {
        "name": "Starter", "price_monthly": 29.00,
        "max_items": 500,   "max_users": 2,
        "features": ["barcode_scan", "csv_import", "basic_stats"],
    },
    "growth": {
        "name": "Growth",  "price_monthly": 79.00,
        "max_items": 5000, "max_users": 10,
        "features": ["barcode_scan", "csv_import", "advanced_stats", "audit_log", "api_access"],
    },
    "enterprise": {
        "name": "Enterprise", "price_monthly": 199.00,
        "max_items": -1,   "max_users": -1,   # unlimited
        "features": ["barcode_scan", "csv_import", "advanced_stats", "audit_log",
                     "api_access", "white_label", "priority_support", "custom_categories"],
    },
}

TRIAL_DAYS = 14

# ── Password hashing ──────────────────────────────────────────────────────────

def _hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk   = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), HASH_ITERATIONS)
    return f"pbkdf2:sha256:{HASH_ITERATIONS}${salt}${dk.hex()}"

def _verify_password(password: str, stored: str) -> bool:
    if stored.startswith("pbkdf2:sha256:"):
        try:
            _, _, rest     = stored.split(":", 2)
            iters_s, salt, expected = rest.split("$")
            dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iters_s))
            return secrets.compare_digest(dk.hex(), expected)
        except Exception:
            return False
    return secrets.compare_digest(hashlib.sha256(password.encode()).hexdigest(), stored)

# ── Connection ────────────────────────────────────────────────────────────────

def _now():
    return datetime.now(timezone.utc).isoformat()

def _future(days: int):
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()

def _uid():
    return str(uuid.uuid4())

# get_connection is imported from db_connection.py
# It transparently supports SQLite (default) and PostgreSQL (set DATABASE_URL env var)

# ── Schema ────────────────────────────────────────────────────────────────────

def init_db():
    with get_connection() as conn:
        conn.executescript("""
            -- Each grocery store = one tenant
            CREATE TABLE IF NOT EXISTS stores (
                id           TEXT PRIMARY KEY,
                name         TEXT NOT NULL CHECK(length(name) <= 100),
                slug         TEXT UNIQUE NOT NULL,          -- URL identifier: /scan/<slug>
                email        TEXT NOT NULL,                  -- billing/contact email
                phone        TEXT,
                address      TEXT,
                logo_url     TEXT,
                timezone     TEXT NOT NULL DEFAULT 'UTC',
                currency     TEXT NOT NULL DEFAULT 'AUD',
                status       TEXT NOT NULL DEFAULT 'trial', -- trial|active|suspended|cancelled
                created_at   TEXT NOT NULL,
                updated_at   TEXT NOT NULL
            );

            -- Users scoped to a store
            CREATE TABLE IF NOT EXISTS store_users (
                id            TEXT PRIMARY KEY,
                store_id      TEXT NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
                email         TEXT NOT NULL CHECK(length(email) <= 254),
                password_hash TEXT NOT NULL,
                role          TEXT NOT NULL DEFAULT 'staff', -- owner|manager|staff
                name          TEXT NOT NULL DEFAULT '',
                is_active     INTEGER NOT NULL DEFAULT 1,
                last_login    TEXT,
                created_at    TEXT NOT NULL,
                UNIQUE(store_id, email)
            );

            -- Products scoped to a store
            CREATE TABLE IF NOT EXISTS items (
                id           TEXT PRIMARY KEY,
                store_id     TEXT NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
                barcode_id   TEXT NOT NULL CHECK(length(barcode_id) <= 100),
                name         TEXT NOT NULL CHECK(length(name) <= 200),
                price        REAL NOT NULL CHECK(price >= 0),
                compare_price REAL,                          -- strike-through "was" price
                category     TEXT NOT NULL DEFAULT 'Other' CHECK(length(category) <= 50),
                unit         TEXT DEFAULT '',                -- 'kg', 'ea', 'L' etc
                sku          TEXT DEFAULT '',
                is_active    INTEGER NOT NULL DEFAULT 1,
                last_updated TEXT NOT NULL,
                UNIQUE(store_id, barcode_id)
            );

            -- Subscription & billing per store
            CREATE TABLE IF NOT EXISTS subscriptions (
                id              TEXT PRIMARY KEY,
                store_id        TEXT UNIQUE NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
                plan            TEXT NOT NULL DEFAULT 'starter',
                status          TEXT NOT NULL DEFAULT 'trialing', -- trialing|active|past_due|cancelled
                trial_ends_at   TEXT NOT NULL,
                current_period_start TEXT,
                current_period_end   TEXT,
                cancel_at_period_end INTEGER NOT NULL DEFAULT 0,
                created_at      TEXT NOT NULL,
                updated_at      TEXT NOT NULL
            );

            -- Billing invoice history
            CREATE TABLE IF NOT EXISTS invoices (
                id           TEXT PRIMARY KEY,
                store_id     TEXT NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
                plan         TEXT NOT NULL,
                amount       REAL NOT NULL,
                currency     TEXT NOT NULL DEFAULT 'AUD',
                status       TEXT NOT NULL DEFAULT 'pending', -- pending|paid|failed
                period_start TEXT NOT NULL,
                period_end   TEXT NOT NULL,
                paid_at      TEXT,
                created_at   TEXT NOT NULL
            );

            -- Price change audit log (Growth+ plans)
            CREATE TABLE IF NOT EXISTS audit_log (
                id           TEXT PRIMARY KEY,
                store_id     TEXT NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
                user_id      TEXT NOT NULL,
                user_email   TEXT NOT NULL,
                barcode_id   TEXT NOT NULL,
                item_name    TEXT NOT NULL,
                old_price    REAL,
                new_price    REAL NOT NULL,
                action       TEXT NOT NULL DEFAULT 'price_update', -- price_update|create|delete|bulk_import
                created_at   TEXT NOT NULL
            );

            -- Super-admin users (Scansift staff)
            CREATE TABLE IF NOT EXISTS super_admins (
                id            TEXT PRIMARY KEY,
                email         TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                name          TEXT NOT NULL DEFAULT '',
                created_at    TEXT NOT NULL
            );

            -- Indexes
            CREATE INDEX IF NOT EXISTS idx_items_store    ON items(store_id);
            CREATE INDEX IF NOT EXISTS idx_items_barcode  ON items(store_id, barcode_id);
            CREATE INDEX IF NOT EXISTS idx_items_category ON items(store_id, category);
            CREATE INDEX IF NOT EXISTS idx_items_name     ON items(store_id, name);
            CREATE INDEX IF NOT EXISTS idx_users_store    ON store_users(store_id);
            CREATE INDEX IF NOT EXISTS idx_audit_store    ON audit_log(store_id);
            CREATE INDEX IF NOT EXISTS idx_invoices_store ON invoices(store_id);
        """)

        # Seed super-admin
        if conn.execute("SELECT COUNT(*) FROM super_admins").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO super_admins (id,email,password_hash,name,created_at) VALUES (?,?,?,?,?)",
                (_uid(), "admin@scansift.io", _hash_password("SuperAdmin123!"), "Scansift Admin", _now())
            )

        # Seed one demo store for development
        if conn.execute("SELECT COUNT(*) FROM stores").fetchone()[0] == 0:
            _seed_demo_store(conn)


def _seed_demo_store(conn):
    store_id = _uid()
    now      = _now()
    conn.execute(
        "INSERT INTO stores (id,name,slug,email,phone,address,timezone,currency,status,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (store_id, "Demo Grocery Store", "demo-grocery", "owner@democstore.com",
         "+61 400 000 000", "123 Demo St, Sydney NSW 2000", "Australia/Sydney", "AUD", "active", now, now)
    )
    # Owner user
    user_id = _uid()
    conn.execute(
        "INSERT INTO store_users (id,store_id,email,password_hash,role,name,created_at) VALUES (?,?,?,?,?,?,?)",
        (user_id, store_id, "owner@demostore.com", _hash_password("Demo1234!"), "owner", "Demo Owner", now)
    )
    # Subscription (active Growth)
    conn.execute(
        "INSERT INTO subscriptions (id,store_id,plan,status,trial_ends_at,current_period_start,current_period_end,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (_uid(), store_id, "growth", "active", _future(-1), now, _future(30), now, now)
    )
    # Demo items
    items = [
        ("5901234123457", "Organic Full Cream Milk 2L",    4.50,  5.00,  "Dairy",     "2L"),
        ("4006381333931", "Free Range Eggs 12pk",          7.99,  9.99,  "Dairy",     "12pk"),
        ("9310015508509", "Sourdough Bread 700g",          5.50,  None,  "Bakery",    "700g"),
        ("9300633700018", "Greek Yoghurt 500g",            3.75,  4.50,  "Dairy",     "500g"),
        ("8076800195057", "Barilla Spaghetti 500g",        2.20,  None,  "Pantry",    "500g"),
        ("5000112637922", "Heinz Baked Beans 420g",        1.80,  None,  "Pantry",    "420g"),
        ("9310158001576", "Chicken Breast Fillet 500g",    9.99,  12.99, "Meat",      "500g"),
        ("9310158004393", "Atlantic Salmon Fillet 300g",  12.50,  None,  "Seafood",   "300g"),
        ("9300617100398", "Orange Juice 2L",               4.20,  5.00,  "Beverages", "2L"),
        ("5449000000996", "Coca-Cola 1.25L",               3.60,  None,  "Beverages", "1.25L"),
        ("9310170101560", "Cheddar Cheese Block 500g",     6.50,  7.99,  "Dairy",     "500g"),
        ("9300617370095", "Frozen Mixed Vegetables 1kg",   3.20,  None,  "Frozen",    "1kg"),
    ]
    for b, n, p, cp, cat, unit in items:
        conn.execute(
            "INSERT INTO items (id,store_id,barcode_id,name,price,compare_price,category,unit,last_updated) VALUES (?,?,?,?,?,?,?,?,?)",
            (_uid(), store_id, b, n, p, cp, cat, unit, now)
        )


# ── Store CRUD ────────────────────────────────────────────────────────────────

def store_create(name: str, slug: str, email: str, plan: str = "starter") -> dict:
    store_id = _uid()
    now      = _now()
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO stores (id,name,slug,email,timezone,currency,status,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (store_id, name[:100], slug.lower().strip(), email.lower().strip(),
             "UTC", "AUD", "trial", now, now)
        )
        conn.execute(
            "INSERT INTO subscriptions (id,store_id,plan,status,trial_ends_at,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
            (_uid(), store_id, plan, "trialing", _future(TRIAL_DAYS), now, now)
        )
    return store_get(store_id)

def store_get(store_id: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM stores WHERE id=?", (store_id,)).fetchone()
    return dict(row) if row else None

def store_get_by_slug(slug: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM stores WHERE slug=?", (slug.lower(),)).fetchone()
    return dict(row) if row else None

def store_list(status: str = "", limit: int = 100, offset: int = 0) -> list:
    sql, params = "SELECT s.*, sub.plan, sub.status as sub_status, sub.trial_ends_at FROM stores s LEFT JOIN subscriptions sub ON sub.store_id=s.id WHERE 1=1", []
    if status:
        sql += " AND s.status=?"; params.append(status)
    sql += " ORDER BY s.created_at DESC LIMIT ? OFFSET ?"
    params += [limit, offset]
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]

def store_update(store_id: str, **kwargs) -> dict:
    allowed = {"name", "email", "phone", "address", "logo_url", "timezone", "currency", "status"}
    updates = {k: v for k, v in kwargs.items() if k in allowed}
    if not updates: return store_get(store_id)
    updates["updated_at"] = _now()
    sql = "UPDATE stores SET " + ", ".join(f"{k}=?" for k in updates) + " WHERE id=?"
    with get_connection() as conn:
        conn.execute(sql, list(updates.values()) + [store_id])
    return store_get(store_id)

def store_suspend(store_id: str):
    store_update(store_id, status="suspended")

def store_activate(store_id: str):
    store_update(store_id, status="active")

# ── Subscription ──────────────────────────────────────────────────────────────

def subscription_get(store_id: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM subscriptions WHERE store_id=?", (store_id,)).fetchone()
    return dict(row) if row else None

def subscription_upgrade(store_id: str, plan: str) -> dict:
    now = _now()
    with get_connection() as conn:
        conn.execute(
            "UPDATE subscriptions SET plan=?,status='active',current_period_start=?,current_period_end=?,updated_at=? WHERE store_id=?",
            (plan, now, _future(30), now, store_id)
        )
        conn.execute("UPDATE stores SET status='active',updated_at=? WHERE id=?", (now, store_id))
        # Create invoice
        plan_info = PLANS.get(plan, PLANS["starter"])
        conn.execute(
            "INSERT INTO invoices (id,store_id,plan,amount,currency,status,period_start,period_end,paid_at,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (_uid(), store_id, plan, plan_info["price_monthly"], "AUD", "paid", now, _future(30), now, now)
        )
    return subscription_get(store_id)

def subscription_is_active(store_id: str) -> bool:
    sub = subscription_get(store_id)
    if not sub: return False
    if sub["status"] == "active": return True
    if sub["status"] == "trialing":
        return datetime.now(timezone.utc).isoformat() < sub["trial_ends_at"]
    return False

def subscription_get_plan_limits(store_id: str) -> dict:
    sub = subscription_get(store_id)
    plan_key = sub["plan"] if sub else "starter"
    return PLANS.get(plan_key, PLANS["starter"])

def trial_days_remaining(store_id: str) -> int:
    sub = subscription_get(store_id)
    if not sub or sub["status"] != "trialing": return 0
    delta = datetime.fromisoformat(sub["trial_ends_at"]) - datetime.now(timezone.utc)
    return max(0, delta.days)

def invoice_list(store_id: str) -> list:
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM invoices WHERE store_id=? ORDER BY created_at DESC", (store_id,)
        ).fetchall()]

# ── Store Users ───────────────────────────────────────────────────────────────

def user_create(store_id: str, email: str, password: str, role: str = "staff", name: str = "") -> dict | None:
    # Check plan user limit
    limits = subscription_get_plan_limits(store_id)
    max_u  = limits["max_users"]
    if max_u > 0:
        with get_connection() as conn:
            count = conn.execute("SELECT COUNT(*) FROM store_users WHERE store_id=? AND is_active=1", (store_id,)).fetchone()[0]
        if count >= max_u:
            return None  # plan limit reached
    uid = _uid()
    try:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO store_users (id,store_id,email,password_hash,role,name,created_at) VALUES (?,?,?,?,?,?,?)",
                (uid, store_id, email.lower().strip()[:254], _hash_password(password), role, name[:100], _now())
            )
        return user_get(uid)
    except Exception:
        return None  # Duplicate email or other DB constraint violation

def user_get(user_id: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM store_users WHERE id=?", (user_id,)).fetchone()
    return dict(row) if row else None

def user_get_by_email(email: str) -> dict | None:
    """Look up any active user by email address (cross-store)."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM store_users WHERE email=? AND is_active=1",
            (email.lower().strip(),)
        ).fetchone()
    return dict(row) if row else None

def user_authenticate(store_id: str, email: str, password: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM store_users WHERE store_id=? AND email=? AND is_active=1",
            (store_id, email.lower().strip())
        ).fetchone()
    if not row: return None
    u = dict(row)
    if not _verify_password(password, u["password_hash"]): return None
    with get_connection() as conn:
        conn.execute("UPDATE store_users SET last_login=? WHERE id=?", (_now(), u["id"]))
    return u

def user_authenticate_any_store(email: str, password: str) -> dict | None:
    """Login by email across all stores — returns user + store_id."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM store_users WHERE email=? AND is_active=1",
            (email.lower().strip(),)
        ).fetchone()
    if not row: return None
    u = dict(row)
    if not _verify_password(password, u["password_hash"]): return None
    with get_connection() as conn:
        conn.execute("UPDATE store_users SET last_login=? WHERE id=?", (_now(), u["id"]))
    return u

def user_list(store_id: str) -> list:
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT id,email,role,name,is_active,last_login,created_at FROM store_users WHERE store_id=? ORDER BY created_at",
            (store_id,)
        ).fetchall()]

def user_change_password(user_id: str, new_password: str) -> bool:
    with get_connection() as conn:
        return conn.execute("UPDATE store_users SET password_hash=? WHERE id=?",
            (_hash_password(new_password), user_id)).rowcount > 0

def user_deactivate(user_id: str):
    with get_connection() as conn:
        conn.execute("UPDATE store_users SET is_active=0 WHERE id=?", (user_id,))

# ── Items (multi-tenant) ──────────────────────────────────────────────────────

def item_check_limit(store_id: str) -> bool:
    """Return True if store can add more items."""
    limits   = subscription_get_plan_limits(store_id)
    max_i    = limits["max_items"]
    if max_i < 0: return True   # unlimited
    with get_connection() as conn:
        count = conn.execute("SELECT COUNT(*) FROM items WHERE store_id=? AND is_active=1", (store_id,)).fetchone()[0]
    return count < max_i

def item_get_all(store_id: str, search="", category="", limit=200, offset=0) -> list:
    sql    = "SELECT * FROM items WHERE store_id=? AND is_active=1"
    params = [store_id]
    if search:
        sql += " AND (LOWER(name) LIKE ? OR barcode_id LIKE ? OR sku LIKE ?)"
        params += [f"%{search.lower()}%", f"%{search}%", f"%{search.lower()}%"]
    if category and category != "All":
        sql += " AND category=?"; params.append(category)
    sql += " ORDER BY last_updated DESC LIMIT ? OFFSET ?"
    params += [min(limit, 500), offset]
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]

def item_get_by_barcode(store_id: str, barcode_id: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM items WHERE store_id=? AND barcode_id=? AND is_active=1",
            (store_id, barcode_id)
        ).fetchone()
    return dict(row) if row else None

def item_upsert(store_id: str, barcode_id: str, name: str, price: float,
                category: str, unit: str = "", sku: str = "", compare_price=None,
                user_id: str = "", user_email: str = "") -> dict:
    now      = _now()
    existing = item_get_by_barcode(store_id, barcode_id)
    old_price= existing["price"] if existing else None
    item_id  = existing["id"] if existing else _uid()

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO items (id,store_id,barcode_id,name,price,compare_price,category,unit,sku,last_updated)
            VALUES (?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(store_id,barcode_id) DO UPDATE SET
                name=excluded.name, price=excluded.price, compare_price=excluded.compare_price,
                category=excluded.category, unit=excluded.unit, sku=excluded.sku,
                last_updated=excluded.last_updated, is_active=1
        """, (item_id, store_id, barcode_id[:100], name[:200], price,
              compare_price, category[:50], unit[:20], sku[:50], now))

        # Audit log entry
        if user_id:
            action = "create" if not existing else "price_update"
            conn.execute(
                "INSERT INTO audit_log (id,store_id,user_id,user_email,barcode_id,item_name,old_price,new_price,action,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (_uid(), store_id, user_id, user_email, barcode_id, name, old_price, price, action, now)
            )
    return item_get_by_barcode(store_id, barcode_id)

def item_delete(store_id: str, barcode_id: str, user_id: str = "", user_email: str = "") -> bool:
    item = item_get_by_barcode(store_id, barcode_id)
    if not item: return False
    now = _now()
    with get_connection() as conn:
        conn.execute("UPDATE items SET is_active=0,last_updated=? WHERE store_id=? AND barcode_id=?",
            (now, store_id, barcode_id))
        if user_id:
            conn.execute(
                "INSERT INTO audit_log (id,store_id,user_id,user_email,barcode_id,item_name,old_price,new_price,action,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (_uid(), store_id, user_id, user_email, barcode_id, item["name"], item["price"], 0, "delete", now)
            )
    return True

def item_bulk_upsert(store_id: str, items: list, user_id: str = "", user_email: str = "") -> int:
    if not item_check_limit(store_id):
        return -1   # over plan limit
    now = _now()
    with get_connection() as conn:
        for i in items:
            old = conn.execute("SELECT price FROM items WHERE store_id=? AND barcode_id=?",
                (store_id, str(i["barcode_id"])[:100])).fetchone()
            item_id = _uid()
            conn.execute("""
                INSERT INTO items (id,store_id,barcode_id,name,price,compare_price,category,unit,sku,last_updated)
                VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(store_id,barcode_id) DO UPDATE SET
                    name=excluded.name, price=excluded.price, compare_price=excluded.compare_price,
                    category=excluded.category, unit=excluded.unit, sku=excluded.sku,
                    last_updated=excluded.last_updated, is_active=1
            """, (item_id, store_id, str(i["barcode_id"])[:100], str(i["name"])[:200],
                  float(i["price"]), i.get("compare_price"), str(i.get("category","Other"))[:50],
                  str(i.get("unit",""))[:20], str(i.get("sku",""))[:50], now))
            if user_id:
                conn.execute(
                    "INSERT INTO audit_log (id,store_id,user_id,user_email,barcode_id,item_name,old_price,new_price,action,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (_uid(), store_id, user_id, user_email, str(i["barcode_id"]), str(i["name"]),
                     old[0] if old else None, float(i["price"]), "bulk_import", now)
                )
    return len(items)

def stats_get(store_id: str) -> dict:
    with get_connection() as conn:
        total  = conn.execute("SELECT COUNT(*) FROM items WHERE store_id=? AND is_active=1", (store_id,)).fetchone()[0]
        cats   = conn.execute("SELECT COUNT(DISTINCT category) FROM items WHERE store_id=? AND is_active=1", (store_id,)).fetchone()[0]
        avg_p  = conn.execute("SELECT AVG(price) FROM items WHERE store_id=? AND is_active=1", (store_id,)).fetchone()[0] or 0
        today  = conn.execute("SELECT COUNT(*) FROM items WHERE store_id=? AND is_active=1 AND last_updated >= date('now')", (store_id,)).fetchone()[0]
        by_cat = conn.execute("SELECT category, COUNT(*) as count FROM items WHERE store_id=? AND is_active=1 GROUP BY category ORDER BY count DESC", (store_id,)).fetchall()
        recent = conn.execute("SELECT barcode_id,item_name,old_price,new_price,user_email,action,created_at FROM audit_log WHERE store_id=? ORDER BY created_at DESC LIMIT 10", (store_id,)).fetchall()
    return {
        "total": total, "categories": cats, "avg_price": round(avg_p, 2),
        "updated_today": today, "by_category": [dict(r) for r in by_cat],
        "recent_changes": [dict(r) for r in recent],
    }

def audit_log_get(store_id: str, limit: int = 50) -> list:
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM audit_log WHERE store_id=? ORDER BY created_at DESC LIMIT ?",
            (store_id, limit)
        ).fetchall()]

# ── Super-Admin ───────────────────────────────────────────────────────────────

def superadmin_authenticate(email: str, password: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM super_admins WHERE email=?", (email.lower(),)).fetchone()
    if not row: return None
    u = dict(row)
    return u if _verify_password(password, u["password_hash"]) else None

def superadmin_stats() -> dict:
    with get_connection() as conn:
        stores_total  = conn.execute("SELECT COUNT(*) FROM stores").fetchone()[0]
        stores_active = conn.execute("SELECT COUNT(*) FROM stores WHERE status='active'").fetchone()[0]
        stores_trial  = conn.execute("SELECT COUNT(*) FROM stores WHERE status='trial'").fetchone()[0]
        items_total   = conn.execute("SELECT COUNT(*) FROM items WHERE is_active=1").fetchone()[0]
        mrr           = conn.execute("""
            SELECT COALESCE(SUM(
                CASE sub.plan
                    WHEN 'starter'    THEN 29.0
                    WHEN 'growth'     THEN 79.0
                    WHEN 'enterprise' THEN 199.0
                    ELSE 0
                END
            ), 0)
            FROM subscriptions sub
            JOIN stores s ON s.id = sub.store_id
            WHERE sub.status='active' AND s.status='active'
        """).fetchone()[0]
        plan_breakdown = conn.execute("""
            SELECT sub.plan, COUNT(*) as count
            FROM subscriptions sub JOIN stores s ON s.id=sub.store_id
            WHERE s.status='active'
            GROUP BY sub.plan
        """).fetchall()
        recent_stores = conn.execute("""
            SELECT s.name, s.email, s.status, s.created_at, sub.plan, sub.status as sub_status
            FROM stores s LEFT JOIN subscriptions sub ON sub.store_id=s.id
            ORDER BY s.created_at DESC LIMIT 10
        """).fetchall()
    return {
        "stores_total": stores_total, "stores_active": stores_active,
        "stores_trial": stores_trial, "items_total": items_total,
        "mrr": round(mrr, 2), "arr": round(mrr * 12, 2),
        "plan_breakdown": [dict(r) for r in plan_breakdown],
        "recent_stores": [dict(r) for r in recent_stores],
    }
