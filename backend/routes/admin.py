"""
/api/admin — Super-admin platform management routes
Only accessible with a super_admin JWT
"""
from flask import Blueprint, request, jsonify
from backend.models.database import (
    superadmin_stats, store_list, store_get, store_update,
    store_suspend, store_activate, subscription_upgrade,
    subscription_get, invoice_list, user_list, PLANS
)
from backend.middleware.auth import require_superadmin
from backend.utils.rate_limit import rate_limit

admin_bp = Blueprint("admin", __name__)


@admin_bp.get("/stats")
@require_superadmin
def platform_stats():
    return jsonify(superadmin_stats()), 200


@admin_bp.get("/stores")
@require_superadmin
def list_stores():
    status = request.args.get("status", "")
    limit  = min(int(request.args.get("limit", 50)), 200)
    offset = max(int(request.args.get("offset", 0)), 0)
    return jsonify({"stores": store_list(status, limit, offset)}), 200


@admin_bp.get("/stores/<store_id>")
@require_superadmin
def get_store(store_id):
    store = store_get(store_id)
    if not store:
        return jsonify({"error": "Store not found"}), 404
    sub      = subscription_get(store_id)
    users    = user_list(store_id)
    invoices = invoice_list(store_id)
    return jsonify({"store": store, "subscription": sub,
                    "users": users, "invoices": invoices}), 200


@admin_bp.patch("/stores/<store_id>/suspend")
@require_superadmin
def suspend_store(store_id):
    store = store_get(store_id)
    if not store:
        return jsonify({"error": "Store not found"}), 404
    store_suspend(store_id)
    # Notify the store owner by email
    try:
        from backend.utils.email import send_store_suspended
        send_store_suspended(store["email"], store["name"])
    except Exception:
        pass
    return jsonify({"message": f"Store {store_id} suspended"}), 200


@admin_bp.patch("/stores/<store_id>/activate")
@require_superadmin
def activate_store(store_id):
    if not store_get(store_id):
        return jsonify({"error": "Store not found"}), 404
    store_activate(store_id)
    return jsonify({"message": f"Store {store_id} activated"}), 200


@admin_bp.patch("/stores/<store_id>/plan")
@require_superadmin
def change_plan(store_id):
    data = request.get_json(silent=True) or {}
    plan = str(data.get("plan", ""))
    if plan not in PLANS:
        return jsonify({"error": f"Invalid plan. Choose: {', '.join(PLANS)}"}), 422
    store = store_get(store_id)
    if not store:
        return jsonify({"error": "Store not found"}), 404
    sub = subscription_upgrade(store_id, plan)
    # Notify the store owner of the plan change
    try:
        from backend.utils.email import send_subscription_upgraded
        send_subscription_upgraded(
            store["email"], store["name"],
            PLANS[plan]["name"], PLANS[plan]["price_monthly"]
        )
    except Exception:
        pass
    return jsonify({"message": f"Plan updated to {plan}", "subscription": sub}), 200


@admin_bp.get("/plans")
@require_superadmin
def list_plans():
    return jsonify({"plans": PLANS}), 200
