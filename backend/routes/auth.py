"""
/api/auth — Store user auth + store self-registration
"""
import jwt, datetime, re
from flask import Blueprint, request, jsonify, current_app
from backend.models.database import (
    user_authenticate_any_store, user_change_password, user_get_by_email,
    superadmin_authenticate, store_create, store_get_by_slug, store_get,
    user_create, subscription_get, trial_days_remaining,
    subscription_get_plan_limits, PLANS, TRIAL_DAYS
)
from backend.middleware.auth import require_auth
from backend.utils.rate_limit import rate_limit

auth_bp = Blueprint("auth", __name__)

_SLUG_RE  = re.compile(r'^[a-z0-9][a-z0-9\-]{2,49}$')
_EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def _make_store_token(user: dict) -> str:
    payload = {
        "type":     "store_user",
        "sub":      user["id"],
        "store_id": user["store_id"],
        "email":    user["email"],
        "role":     user["role"],
        "name":     user.get("name", ""),
        "iat":      datetime.datetime.utcnow(),
        "exp":      datetime.datetime.utcnow() + datetime.timedelta(hours=12),
    }
    return jwt.encode(payload, current_app.config["JWT_SECRET"], algorithm="HS256")


def _make_admin_token(admin: dict) -> str:
    payload = {
        "type":  "super_admin",
        "sub":   admin["id"],
        "email": admin["email"],
        "name":  admin.get("name", ""),
        "iat":   datetime.datetime.utcnow(),
        "exp":   datetime.datetime.utcnow() + datetime.timedelta(hours=8),
    }
    return jwt.encode(payload, current_app.config["JWT_SECRET"], algorithm="HS256")


# ── Store self-registration (SaaS signup) ─────────────────────────────────────

@auth_bp.post("/register")
@rate_limit(max_calls=5, window_seconds=300)
def register():
    """Create a new store + owner account. Starts 14-day trial."""
    data         = request.get_json(silent=True) or {}
    store_name   = str(data.get("store_name",  "")).strip()[:100]
    slug         = str(data.get("slug",         "")).strip().lower()
    email        = str(data.get("email",        "")).strip().lower()
    password     = str(data.get("password",     ""))
    owner_name   = str(data.get("owner_name",   "")).strip()[:100]
    plan         = str(data.get("plan",         "starter"))

    errors = {}
    if not store_name:                           errors["store_name"] = "Required"
    if not slug or not _SLUG_RE.match(slug):     errors["slug"]       = "3-50 lowercase letters, numbers, hyphens"
    if not email or not _EMAIL_RE.match(email):  errors["email"]      = "Valid email required"
    if len(password) < 8:                        errors["password"]   = "Minimum 8 characters"
    if plan not in PLANS:                        errors["plan"]       = f"Must be one of: {', '.join(PLANS)}"
    if errors:
        return jsonify({"error": "Validation failed", "fields": errors}), 422

    # Slug uniqueness
    if store_get_by_slug(slug):
        return jsonify({"error": "Validation failed", "fields": {"slug": "Already taken"}}), 422

    store = store_create(store_name, slug, email, plan)
    user  = user_create(store["id"], email, password, role="owner", name=owner_name)
    if not user:
        return jsonify({"error": "Failed to create account"}), 500

    sub   = subscription_get(store["id"])
    token = _make_store_token(user)

    # ── Send welcome email (non-blocking — failure does not affect response) ──
    try:
        from backend.utils.email import send_welcome
        send_welcome(email, store_name, owner_name or email, TRIAL_DAYS)
    except Exception:
        pass  # Email failure must never break registration

    return jsonify({
        "token": token,
        "user":  {"id": user["id"], "email": user["email"], "role": user["role"], "name": user["name"]},
        "store": {"id": store["id"], "name": store["name"], "slug": store["slug"]},
        "subscription": {"plan": sub["plan"], "status": sub["status"],
                         "trial_days_remaining": trial_days_remaining(store["id"])},
    }), 201


# ── Merchant login ────────────────────────────────────────────────────────────

@auth_bp.post("/login")
@rate_limit(max_calls=10, window_seconds=60)
def login():
    data     = request.get_json(silent=True) or {}
    email    = str(data.get("email",    "")).strip().lower()
    password = str(data.get("password", ""))

    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 422

    user = user_authenticate_any_store(email, password)
    if not user:
        return jsonify({"error": "Invalid credentials"}), 401

    sub   = subscription_get(user["store_id"])
    token = _make_store_token(user)
    return jsonify({
        "token": token,
        "user":  {"id": user["id"], "email": user["email"], "role": user["role"], "name": user["name"]},
        "store_id": user["store_id"],
        "subscription": {
            "plan":   sub["plan"] if sub else "starter",
            "status": sub["status"] if sub else "unknown",
            "trial_days_remaining": trial_days_remaining(user["store_id"]),
        },
    }), 200


# ── Super-admin login ─────────────────────────────────────────────────────────

@auth_bp.post("/admin/login")
@rate_limit(max_calls=5, window_seconds=60)
def admin_login():
    data     = request.get_json(silent=True) or {}
    email    = str(data.get("email",    "")).strip().lower()
    password = str(data.get("password", ""))
    admin    = superadmin_authenticate(email, password)
    if not admin:
        return jsonify({"error": "Invalid credentials"}), 401
    return jsonify({"token": _make_admin_token(admin),
                    "admin": {"id": admin["id"], "email": admin["email"], "name": admin["name"]}}), 200


# ── Token refresh / me ────────────────────────────────────────────────────────

@auth_bp.get("/me")
@require_auth
def me():
    store = store_get(request.store_id)
    sub   = subscription_get(request.store_id)
    return jsonify({
        "user":  request.user,
        "store": store,
        "subscription": {
            "plan":   sub["plan"] if sub else "starter",
            "status": sub["status"] if sub else "unknown",
            "trial_days_remaining": trial_days_remaining(request.store_id),
            "limits": subscription_get_plan_limits(request.store_id),
        },
    }), 200


# ── Change password ───────────────────────────────────────────────────────────

@auth_bp.post("/change-password")
@require_auth
@rate_limit(max_calls=5, window_seconds=300)
def change_password():
    data       = request.get_json(silent=True) or {}
    current_pw = str(data.get("current_password", ""))
    new_pw     = str(data.get("new_password",     ""))
    if not current_pw or not new_pw:
        return jsonify({"error": "current_password and new_password are required"}), 422
    if len(new_pw) < 8:
        return jsonify({"error": "New password must be at least 8 characters"}), 422
    user = user_authenticate_any_store(request.user["email"], current_pw)
    if not user:
        return jsonify({"error": "Current password is incorrect"}), 401
    user_change_password(request.user["sub"], new_pw)
    return jsonify({"message": "Password updated successfully"}), 200


# ── Password reset (forgot password) ─────────────────────────────────────────

@auth_bp.post("/forgot-password")
@rate_limit(max_calls=3, window_seconds=300)
def forgot_password():
    """
    Request a password reset email.
    Always returns 200 to prevent email enumeration attacks.
    """
    data  = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()

    if not email or not _EMAIL_RE.match(email):
        return jsonify({"message": "If that email exists, a reset link has been sent."}), 200

    # Look up the user — silently do nothing if not found
    user = user_get_by_email(email)
    if user:
        store = store_get(user["store_id"])
        try:
            from backend.models.reset_tokens import create_reset_token
            from backend.utils.email import send_password_reset
            token = create_reset_token(email, user["store_id"])
            send_password_reset(email, store["name"] if store else "your store", token)
        except Exception:
            pass  # Never reveal errors to the caller

    return jsonify({"message": "If that email exists, a reset link has been sent."}), 200


@auth_bp.post("/reset-password")
@rate_limit(max_calls=5, window_seconds=300)
def reset_password():
    """Consume a reset token and set a new password."""
    data     = request.get_json(silent=True) or {}
    token    = str(data.get("token",        "")).strip()
    new_pw   = str(data.get("new_password", ""))

    if not token or len(new_pw) < 8:
        return jsonify({"error": "token and new_password (min 8 chars) are required"}), 422

    from backend.models.reset_tokens import consume_reset_token
    entry = consume_reset_token(token)
    if not entry:
        return jsonify({"error": "Reset token is invalid or has expired"}), 400

    user = user_get_by_email(entry["email"])
    if not user:
        return jsonify({"error": "Account not found"}), 404

    user_change_password(user["id"], new_pw)
    return jsonify({"message": "Password reset successfully. You can now log in."}), 200
