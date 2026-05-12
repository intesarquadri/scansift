"""
Auth middleware — JWT validation for store users and super admins
"""
import jwt
from functools import wraps
from flask import request, jsonify, current_app


def _decode(token: str) -> dict | None:
    try:
        return jwt.decode(token, current_app.config["JWT_SECRET"], algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        return {"_error": "Token expired"}
    except jwt.InvalidTokenError:
        return {"_error": "Invalid token"}


def _get_token() -> str | None:
    h = request.headers.get("Authorization", "")
    return h[7:] if h.startswith("Bearer ") else None


def require_auth(f):
    """Require a valid store-user JWT."""
    @wraps(f)
    def wrapped(*args, **kwargs):
        token = _get_token()
        if not token:
            return jsonify({"error": "Authentication required"}), 401
        payload = _decode(token)
        if not payload or "_error" in payload:
            return jsonify({"error": payload.get("_error", "Invalid token") if payload else "Invalid token"}), 401
        if payload.get("type") != "store_user":
            return jsonify({"error": "Invalid token type"}), 401
        request.user     = payload
        request.store_id = payload.get("store_id")
        return f(*args, **kwargs)
    return wrapped


def require_role(*roles):
    """Require specific role(s) within the store: owner > manager > staff."""
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if not hasattr(request, "user"):
                return jsonify({"error": "Authentication required"}), 401
            if request.user.get("role") not in roles:
                return jsonify({"error": f"Requires role: {' or '.join(roles)}"}), 403
            return f(*args, **kwargs)
        return wrapped
    return decorator


def require_superadmin(f):
    """Require a valid super-admin JWT."""
    @wraps(f)
    def wrapped(*args, **kwargs):
        token = _get_token()
        if not token:
            return jsonify({"error": "Authentication required"}), 401
        payload = _decode(token)
        if not payload or "_error" in payload:
            return jsonify({"error": payload.get("_error", "Invalid token") if payload else "Invalid token"}), 401
        if payload.get("type") != "super_admin":
            return jsonify({"error": "Super-admin access required"}), 403
        request.admin = payload
        return f(*args, **kwargs)
    return wrapped


def require_active_subscription(f):
    """Block requests from suspended stores or stores with expired subscriptions."""
    @wraps(f)
    def wrapped(*args, **kwargs):
        from backend.models.database import subscription_is_active, store_get
        # Check store-level suspension first (admin can suspend independently of billing)
        store = store_get(request.store_id)
        if store and store.get("status") == "suspended":
            return jsonify({
                "error": "Store suspended",
                "code":  "STORE_SUSPENDED",
                "message": "Your store has been suspended. Please contact support@scansift.io."
            }), 402
        if not subscription_is_active(request.store_id):
            return jsonify({
                "error": "Subscription inactive",
                "code":  "SUBSCRIPTION_REQUIRED",
                "message": "Your subscription has expired. Please upgrade to continue."
            }), 402
        return f(*args, **kwargs)
    return wrapped


def require_feature(feature: str):
    """Block access to features not in the store's plan."""
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            from backend.models.database import subscription_get_plan_limits
            limits = subscription_get_plan_limits(request.store_id)
            if feature not in limits.get("features", []):
                return jsonify({
                    "error": f"Feature '{feature}' not available on your plan",
                    "code":  "UPGRADE_REQUIRED",
                    "upgrade_to": _suggest_upgrade(feature),
                }), 402
            return f(*args, **kwargs)
        return wrapped
    return decorator


def _suggest_upgrade(feature: str) -> str:
    if feature in ["audit_log", "api_access", "advanced_stats"]:
        return "growth"
    if feature in ["white_label", "priority_support", "custom_categories"]:
        return "enterprise"
    return "growth"
