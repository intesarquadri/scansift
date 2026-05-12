"""
/api/items — Multi-tenant inventory routes
All operations are scoped to request.store_id from the JWT
"""
import csv, io
from flask import Blueprint, request, jsonify
from backend.models.database import (
    item_get_all, item_get_by_barcode, item_upsert, item_delete,
    item_bulk_upsert, item_check_limit, stats_get, audit_log_get,
    subscription_get_plan_limits
)
from backend.middleware.auth import (
    require_auth, require_active_subscription, require_feature, require_role
)
from backend.utils.rate_limit import rate_limit

items_bp = Blueprint("items", __name__)

MAX_NAME    = 200
MAX_BARCODE = 100
MAX_BULK    = 5000


# ── Public customer-facing lookup (no auth) ───────────────────────────────────

@items_bp.get("/lookup/<store_slug>/<barcode_id>")
@rate_limit(max_calls=120, window_seconds=60)
def lookup(store_slug, barcode_id):
    from backend.models.database import store_get_by_slug, subscription_is_active
    store = store_get_by_slug(store_slug)
    if not store:
        return jsonify({"found": False, "error": "Store not found"}), 404
    if store["status"] == "suspended":
        return jsonify({"found": False, "error": "Store unavailable"}), 503
    if not subscription_is_active(store["id"]):
        return jsonify({"found": False, "error": "Store subscription inactive"}), 402

    if len(barcode_id) > MAX_BARCODE:
        return jsonify({"found": False}), 404

    item = item_get_by_barcode(store["id"], barcode_id)
    if not item:
        return jsonify({"found": False, "barcode_id": barcode_id}), 404

    return jsonify({
        "found": True,
        "item": {
            "barcode_id":   item["barcode_id"],
            "name":         item["name"],
            "price":        item["price"],
            "compare_price":item["compare_price"],
            "category":     item["category"],
            "unit":         item["unit"],
            "last_updated": item["last_updated"],
        },
        "store": {
            "name":     store["name"],
            "currency": store["currency"],
        }
    }), 200


# ── Merchant-protected endpoints ──────────────────────────────────────────────

@items_bp.get("/")
@require_auth
@require_active_subscription
def list_items():
    search   = str(request.args.get("search",   ""))[:100]
    category = str(request.args.get("category", ""))[:50]
    limit    = min(int(request.args.get("limit",  200)), 500)
    offset   = max(int(request.args.get("offset",   0)),   0)
    items    = item_get_all(request.store_id, search, category, limit, offset)
    limits   = subscription_get_plan_limits(request.store_id)
    return jsonify({"items": items, "count": len(items), "plan_item_limit": limits["max_items"]}), 200


@items_bp.get("/stats")
@require_auth
@require_active_subscription
def get_stats():
    return jsonify(stats_get(request.store_id)), 200


@items_bp.get("/audit")
@require_auth
@require_active_subscription
@require_feature("audit_log")
@require_role("owner", "manager")
def get_audit():
    limit = min(int(request.args.get("limit", 50)), 200)
    return jsonify({"log": audit_log_get(request.store_id, limit)}), 200


@items_bp.post("/")
@require_auth
@require_active_subscription
def create_item():
    if not item_check_limit(request.store_id):
        limits = subscription_get_plan_limits(request.store_id)
        return jsonify({
            "error":       f"Item limit reached ({limits['max_items']} on your plan)",
            "code":        "ITEM_LIMIT_REACHED",
            "upgrade_to":  "growth" if limits["max_items"] <= 500 else "enterprise",
        }), 402

    data    = request.get_json(silent=True) or {}
    barcode = str(data.get("barcode_id", "")).strip()[:MAX_BARCODE]
    name    = str(data.get("name",       "")).strip()[:MAX_NAME]
    cat     = str(data.get("category",   "Other")).strip()[:50]
    unit    = str(data.get("unit",       "")).strip()[:20]
    sku     = str(data.get("sku",        "")).strip()[:50]
    try:    price = float(data.get("price", -1))
    except: price = -1
    try:    compare_price = float(data["compare_price"]) if data.get("compare_price") else None
    except: compare_price = None

    errors = {}
    if not barcode: errors["barcode_id"] = "Required"
    if not name:    errors["name"]       = "Required"
    if price < 0:   errors["price"]      = "Must be a non-negative number"
    if errors:
        return jsonify({"error": "Validation failed", "fields": errors}), 422

    item = item_upsert(request.store_id, barcode, name, price, cat, unit, sku, compare_price,
                       request.user["sub"], request.user["email"])
    return jsonify(item), 201


@items_bp.put("/<barcode_id>")
@require_auth
@require_active_subscription
def update_item(barcode_id):
    existing = item_get_by_barcode(request.store_id, barcode_id)
    if not existing: return jsonify({"error": "Not found"}), 404

    data    = request.get_json(silent=True) or {}
    name    = str(data.get("name",     existing["name"])).strip()[:MAX_NAME]
    cat     = str(data.get("category", existing["category"])).strip()[:50]
    unit    = str(data.get("unit",     existing.get("unit",""))).strip()[:20]
    sku     = str(data.get("sku",      existing.get("sku",""))).strip()[:50]
    try:    price = float(data.get("price", existing["price"]))
    except: return jsonify({"error": "Invalid price"}), 422
    try:    compare_price = float(data["compare_price"]) if data.get("compare_price") is not None else existing.get("compare_price")
    except: compare_price = existing.get("compare_price")

    item = item_upsert(request.store_id, barcode_id, name, price, cat, unit, sku, compare_price,
                       request.user["sub"], request.user["email"])
    return jsonify(item), 200


@items_bp.delete("/<barcode_id>")
@require_auth
@require_active_subscription
@require_role("owner", "manager")
def delete_item(barcode_id):
    ok = item_delete(request.store_id, barcode_id,
                     request.user["sub"], request.user["email"])
    return (jsonify({"deleted": barcode_id}), 200) if ok \
        else (jsonify({"error": "Not found"}), 404)


@items_bp.post("/bulk")
@require_auth
@require_active_subscription
@require_role("owner", "manager")
def bulk_upsert():
    data = request.get_json(silent=True) or {}
    items_list = data.get("items", [])
    if not isinstance(items_list, list) or not items_list:
        return jsonify({"error": "Provide a non-empty 'items' array"}), 422
    if len(items_list) > MAX_BULK:
        return jsonify({"error": f"Max {MAX_BULK} items per request"}), 422

    valid, invalid = [], []
    for i, item in enumerate(items_list):
        if item.get("barcode_id") and item.get("name") and item.get("price") is not None:
            valid.append(item)
        else:
            invalid.append({"index": i, "item": item})
    if not valid:
        return jsonify({"error": "No valid items", "invalid": invalid}), 422

    count = item_bulk_upsert(request.store_id, valid,
                             request.user["sub"], request.user["email"])
    if count == -1:
        limits = subscription_get_plan_limits(request.store_id)
        return jsonify({"error": f"Item limit reached ({limits['max_items']} on your plan)",
                        "code": "ITEM_LIMIT_REACHED"}), 402
    return jsonify({"imported": count, "skipped": len(invalid), "invalid": invalid}), 200


@items_bp.post("/csv")
@require_auth
@require_active_subscription
@require_role("owner", "manager")
def csv_upload():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400
    f = request.files["file"]
    if not f.filename.lower().endswith(".csv"):
        return jsonify({"error": "File must be .csv"}), 400

    content = f.read(10 * 1024 * 1024).decode("utf-8-sig")
    reader  = csv.DictReader(io.StringIO(content))
    required = {"barcode_id", "name", "price"}
    if not reader.fieldnames or not required.issubset({h.strip().lower() for h in reader.fieldnames}):
        return jsonify({"error": f"CSV must contain: {', '.join(sorted(required))} (category, unit, sku optional)"}), 422

    valid, invalid = [], []
    for i, row in enumerate(reader):
        if i >= MAX_BULK: break
        row = {k.strip().lower(): str(v).strip() for k, v in row.items()}
        try:
            price = float(row["price"]); assert price >= 0
            assert row["barcode_id"] and row["name"]
            valid.append({
                "barcode_id":    row["barcode_id"][:MAX_BARCODE],
                "name":          row["name"][:MAX_NAME],
                "price":         price,
                "category":      row.get("category", "Other")[:50] or "Other",
                "unit":          row.get("unit", "")[:20],
                "sku":           row.get("sku",  "")[:50],
                "compare_price": float(row["compare_price"]) if row.get("compare_price") else None,
            })
        except Exception as e:
            invalid.append({"row": i + 2, "reason": str(e)})

    if not valid:
        return jsonify({"error": "No valid rows", "invalid": invalid}), 422

    count = item_bulk_upsert(request.store_id, valid,
                             request.user["sub"], request.user["email"])
    if count == -1:
        limits = subscription_get_plan_limits(request.store_id)
        return jsonify({"error": f"Item limit reached ({limits['max_items']} on your plan)",
                        "code": "ITEM_LIMIT_REACHED"}), 402
    return jsonify({"imported": count, "skipped": len(invalid), "invalid": invalid}), 200
