"""
/api/store — Store self-management (profile, subscription, team)
"""
from flask import Blueprint, request, jsonify
from backend.models.database import (
    store_get, store_update, subscription_get, subscription_upgrade,
    invoice_list, user_list, user_create, user_deactivate,
    trial_days_remaining, PLANS, subscription_get_plan_limits
)
from backend.middleware.auth import (
    require_auth, require_active_subscription, require_role
)
from backend.utils.rate_limit import rate_limit

store_bp = Blueprint("store", __name__)


@store_bp.get("/profile")
@require_auth
def get_profile():
    store = store_get(request.store_id)
    sub   = subscription_get(request.store_id)
    return jsonify({
        "store": store,
        "subscription": {
            **sub,
            "trial_days_remaining": trial_days_remaining(request.store_id),
            "plan_details": PLANS.get(sub["plan"], {}),
        },
    }), 200


@store_bp.patch("/profile")
@require_auth
@require_role("owner")
def update_profile():
    data  = request.get_json(silent=True) or {}
    store = store_update(request.store_id,
        name=data.get("name"), phone=data.get("phone"),
        address=data.get("address"), timezone=data.get("timezone"),
        logo_url=data.get("logo_url"),
    )
    return jsonify({"store": store}), 200


# ── Subscription & billing ────────────────────────────────────────────────────

@store_bp.get("/subscription")
@require_auth
def get_subscription():
    sub = subscription_get(request.store_id)
    return jsonify({
        "subscription": {
            **sub,
            "trial_days_remaining": trial_days_remaining(request.store_id),
            "plan_details":  PLANS.get(sub["plan"], {}),
            "all_plans":     PLANS,
        }
    }), 200


@store_bp.post("/subscription/upgrade")
@require_auth
@require_role("owner")
@rate_limit(max_calls=10, window_seconds=60)
def upgrade_plan():
    data = request.get_json(silent=True) or {}
    plan = str(data.get("plan", ""))
    if plan not in PLANS:
        return jsonify({"error": f"Invalid plan. Choose: {', '.join(PLANS)}"}), 422
    current = subscription_get(request.store_id)
    if current and current["plan"] == plan:
        return jsonify({"error": "Already on this plan"}), 422
    sub = subscription_upgrade(request.store_id, plan)
    # Notify the store owner of the upgrade
    try:
        from backend.utils.email import send_subscription_upgraded
        store = store_get(request.store_id)
        if store:
            send_subscription_upgraded(
                store["email"], store["name"],
                PLANS[plan]["name"], PLANS[plan]["price_monthly"]
            )
    except Exception:
        pass
    return jsonify({
        "message": f"Upgraded to {PLANS[plan]['name']}",
        "subscription": sub,
    }), 200


@store_bp.get("/invoices")
@require_auth
@require_role("owner")
def get_invoices():
    return jsonify({"invoices": invoice_list(request.store_id)}), 200


# ── Team management ───────────────────────────────────────────────────────────

@store_bp.get("/team")
@require_auth
@require_role("owner", "manager")
def list_team():
    return jsonify({"users": user_list(request.store_id)}), 200


@store_bp.post("/team")
@require_auth
@require_active_subscription
@require_role("owner")
def invite_user():
    data     = request.get_json(silent=True) or {}
    email    = str(data.get("email",    "")).strip().lower()
    password = str(data.get("password", ""))
    role     = str(data.get("role",     "staff"))
    name     = str(data.get("name",     "")).strip()[:100]

    if not email or not password:
        return jsonify({"error": "Email and password required"}), 422
    if len(password) < 8:
        return jsonify({"error": "Password minimum 8 characters"}), 422
    if role not in ("owner", "manager", "staff"):
        return jsonify({"error": "Role must be owner, manager, or staff"}), 422

    user = user_create(request.store_id, email, password, role, name)
    if user is None:
        limits = subscription_get_plan_limits(request.store_id)
        return jsonify({
            "error": f"User limit reached ({limits['max_users']} on your plan) or email already exists",
            "code":  "USER_LIMIT_REACHED",
        }), 409

    return jsonify({"user": {
        "id": user["id"], "email": user["email"],
        "role": user["role"], "name": user["name"],
    }}), 201


@store_bp.delete("/team/<user_id>")
@require_auth
@require_role("owner")
def remove_user(user_id):
    if user_id == request.user["sub"]:
        return jsonify({"error": "Cannot deactivate your own account"}), 400
    user_deactivate(user_id)
    return jsonify({"message": "User deactivated"}), 200
