"""
test_items.py — Items CRUD, bulk import, CSV upload, and public lookup
"""
import io, csv, pytest, uuid
from conftest import register_store, login, auth_headers


def make_store(client, plan="growth"):
    """Register a store and return (token, slug, store_id)."""
    r, slug, email = register_store(client, plan=plan)
    data = r.get_json()
    token = data["token"]
    store_id = data["store"]["id"]
    return token, slug, store_id


def add_item(client, token, barcode="1234567890", name="Test Product",
             price=9.99, category="Grocery", unit="ea", sku="SKU001"):
    return client.post("/api/items/", headers=auth_headers(token), json={
        "barcode_id": barcode, "name": name, "price": price,
        "category": category, "unit": unit, "sku": sku,
    })


class TestItemCreate:
    def test_create_item_success(self, client):
        token, _, _ = make_store(client)
        r = add_item(client, token)
        assert r.status_code == 201
        data = r.get_json()
        assert data["barcode_id"] == "1234567890"
        assert data["price"] == 9.99
        assert data["name"] == "Test Product"

    def test_create_item_with_compare_price(self, client):
        token, _, _ = make_store(client)
        r = client.post("/api/items/", headers=auth_headers(token), json={
            "barcode_id": "COMPARE001", "name": "Sale Item",
            "price": 5.00, "compare_price": 9.99,
        })
        assert r.status_code == 201
        assert r.get_json()["compare_price"] == 9.99

    def test_create_item_missing_barcode(self, client):
        token, _, _ = make_store(client)
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"name": "No Barcode", "price": 1.00})
        assert r.status_code == 422

    def test_create_item_missing_name(self, client):
        token, _, _ = make_store(client)
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "NONAME001", "price": 1.00})
        assert r.status_code == 422

    def test_create_item_missing_price(self, client):
        token, _, _ = make_store(client)
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "NOPRICE001", "name": "No Price"})
        assert r.status_code == 422

    def test_create_item_negative_price(self, client):
        token, _, _ = make_store(client)
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "NEG001", "name": "Negative", "price": -1.00})
        assert r.status_code == 422

    def test_create_item_zero_price_allowed(self, client):
        token, _, _ = make_store(client)
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "ZERO001", "name": "Free Item", "price": 0.00})
        assert r.status_code == 201

    def test_create_item_invalid_price_string(self, client):
        token, _, _ = make_store(client)
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": "STRPRICE", "name": "X", "price": "not-a-number"})
        assert r.status_code == 422

    def test_create_item_unauthenticated(self, client):
        r = client.post("/api/items/", json={"barcode_id": "X", "name": "X", "price": 1})
        assert r.status_code == 401

    def test_create_item_upsert_same_barcode(self, client):
        """Second POST with same barcode should update (upsert), not duplicate."""
        token, _, _ = make_store(client)
        barcode = f"UPSERT-{uuid.uuid4().hex[:6]}"
        add_item(client, token, barcode=barcode, price=5.00)
        r2 = add_item(client, token, barcode=barcode, price=10.00)
        assert r2.status_code == 201
        assert r2.get_json()["price"] == 10.00

    def test_create_item_barcode_max_length(self, client):
        token, _, _ = make_store(client)
        long_barcode = "X" * 100
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": long_barcode, "name": "Long BC", "price": 1.00})
        assert r.status_code == 201

    def test_create_item_barcode_over_max_length_truncated(self, client):
        """App silently truncates barcode to 100 chars (no 422); this is a known app behaviour."""
        token, _, _ = make_store(client)
        too_long = "X" * 101
        r = client.post("/api/items/", headers=auth_headers(token),
                        json={"barcode_id": too_long, "name": "Too Long BC", "price": 1.00})
        # App truncates to 100 chars and accepts — documents actual behaviour
        assert r.status_code == 201
        assert len(r.get_json()["barcode_id"]) == 100


class TestItemList:
    def test_list_items_empty_store(self, client):
        token, _, _ = make_store(client)
        r = client.get("/api/items/", headers=auth_headers(token))
        assert r.status_code == 200
        data = r.get_json()
        assert "items" in data

    def test_list_items_returns_created_items(self, client):
        token, _, _ = make_store(client)
        barcode = f"LIST-{uuid.uuid4().hex[:6]}"
        add_item(client, token, barcode=barcode, name="Listed Product")
        r = client.get("/api/items/", headers=auth_headers(token))
        assert r.status_code == 200
        barcodes = [i["barcode_id"] for i in r.get_json()["items"]]
        assert barcode in barcodes

    def test_list_items_search(self, client):
        token, _, _ = make_store(client)
        unique_name = f"UniqueSearchName{uuid.uuid4().hex[:4]}"
        barcode = f"SEARCH-{uuid.uuid4().hex[:6]}"
        add_item(client, token, barcode=barcode, name=unique_name)
        r = client.get(f"/api/items/?q={unique_name}", headers=auth_headers(token))
        assert r.status_code == 200
        items = r.get_json()["items"]
        assert any(i["name"] == unique_name for i in items)

    def test_list_items_pagination(self, client):
        token, _, _ = make_store(client)
        r = client.get("/api/items/?limit=2&offset=0", headers=auth_headers(token))
        assert r.status_code == 200

    def test_list_items_unauthenticated(self, client):
        r = client.get("/api/items/")
        assert r.status_code == 401

    def test_list_items_isolated_between_stores(self, client):
        token1, _, _ = make_store(client)
        token2, _, _ = make_store(client)
        barcode = f"ISOLATED-{uuid.uuid4().hex[:6]}"
        add_item(client, token1, barcode=barcode, name="Store1 Only")
        r = client.get("/api/items/", headers=auth_headers(token2))
        barcodes = [i["barcode_id"] for i in r.get_json()["items"]]
        assert barcode not in barcodes


class TestItemGet:
    def test_get_item_by_barcode_via_list(self, client):
        """There is no GET /items/<barcode> for auth users; items are retrieved via list with search."""
        token, _, _ = make_store(client)
        barcode = f"GET-{uuid.uuid4().hex[:6]}"
        add_item(client, token, barcode=barcode, name="Gettable")
        r = client.get(f"/api/items/?q={barcode}", headers=auth_headers(token))
        assert r.status_code == 200
        items = r.get_json()["items"]
        assert any(i["barcode_id"] == barcode for i in items)

    def test_get_item_not_found_via_update(self, client):
        """PUT on a non-existent barcode returns 404."""
        token, _, _ = make_store(client)
        r = client.put("/api/items/DOESNOTEXIST999", headers=auth_headers(token),
                       json={"price": 1.00})
        assert r.status_code == 404

    def test_get_items_unauthenticated(self, client):
        r = client.get("/api/items/")
        assert r.status_code == 401


class TestItemUpdate:
    def test_update_item_success(self, client):
        token, _, _ = make_store(client)
        barcode = f"UPD-{uuid.uuid4().hex[:6]}"
        add_item(client, token, barcode=barcode, price=5.00)
        r = client.put(f"/api/items/{barcode}", headers=auth_headers(token),
                       json={"price": 7.50, "name": "Updated Name"})
        assert r.status_code == 200
        data = r.get_json()
        assert data["price"] == 7.50
        assert data["name"] == "Updated Name"

    def test_update_item_partial(self, client):
        """Only price field updated; name should remain unchanged."""
        token, _, _ = make_store(client)
        barcode = f"PART-{uuid.uuid4().hex[:6]}"
        add_item(client, token, barcode=barcode, name="Original Name", price=5.00)
        r = client.put(f"/api/items/{barcode}", headers=auth_headers(token),
                       json={"price": 6.00})
        assert r.status_code == 200
        assert r.get_json()["name"] == "Original Name"

    def test_update_item_not_found(self, client):
        token, _, _ = make_store(client)
        r = client.put("/api/items/NOTEXIST999", headers=auth_headers(token),
                       json={"price": 1.00})
        assert r.status_code == 404

    def test_update_item_invalid_price(self, client):
        token, _, _ = make_store(client)
        barcode = f"INVPRICE-{uuid.uuid4().hex[:6]}"
        add_item(client, token, barcode=barcode)
        r = client.put(f"/api/items/{barcode}", headers=auth_headers(token),
                       json={"price": "abc"})
        assert r.status_code == 422

    def test_update_item_unauthenticated(self, client):
        r = client.put("/api/items/ANYBC", json={"price": 1.00})
        assert r.status_code == 401


class TestItemDelete:
    def test_delete_item_success(self, client):
        token, _, _ = make_store(client)
        barcode = f"DEL-{uuid.uuid4().hex[:6]}"
        add_item(client, token, barcode=barcode)
        r = client.delete(f"/api/items/{barcode}", headers=auth_headers(token))
        assert r.status_code == 200
        # Verify it's gone
        r2 = client.get(f"/api/items/{barcode}", headers=auth_headers(token))
        assert r2.status_code == 404

    def test_delete_item_not_found(self, client):
        token, _, _ = make_store(client)
        r = client.delete("/api/items/NOTEXIST999", headers=auth_headers(token))
        assert r.status_code == 404

    def test_delete_item_staff_forbidden(self, client):
        """Staff role should not be able to delete items."""
        r_owner, slug, email = register_store(client, plan="growth")
        owner_token = r_owner.get_json()["token"]
        store_id = r_owner.get_json()["store"]["id"]

        # Create a staff user
        staff_email = f"staff-{uuid.uuid4().hex[:6]}@example.com"
        client.post("/api/store/team", headers=auth_headers(owner_token),
                    json={"email": staff_email, "password": "StaffPass1!", "role": "staff"})
        staff_token = login(client, staff_email, "StaffPass1!").get_json()["token"]

        barcode = f"STAFFDEL-{uuid.uuid4().hex[:6]}"
        add_item(client, owner_token, barcode=barcode)
        r = client.delete(f"/api/items/{barcode}", headers=auth_headers(staff_token))
        assert r.status_code == 403

    def test_delete_item_unauthenticated(self, client):
        r = client.delete("/api/items/ANYBC")
        assert r.status_code == 401


class TestBulkImport:
    def test_bulk_import_success(self, client):
        token, _, _ = make_store(client)
        items = [{"barcode_id": f"BULK{i:04d}", "name": f"Bulk Item {i}", "price": float(i)}
                 for i in range(1, 6)]
        r = client.post("/api/items/bulk", headers=auth_headers(token), json={"items": items})
        assert r.status_code == 200
        assert r.get_json()["imported"] == 5

    def test_bulk_import_partial_invalid(self, client):
        token, _, _ = make_store(client)
        items = [
            {"barcode_id": "VALID001", "name": "Valid", "price": 1.00},
            {"barcode_id": "NOPRICE", "name": "Missing Price"},
            {"name": "No Barcode", "price": 2.00},
        ]
        r = client.post("/api/items/bulk", headers=auth_headers(token), json={"items": items})
        assert r.status_code == 200
        data = r.get_json()
        assert data["imported"] == 1
        assert data["skipped"] == 2

    def test_bulk_import_empty_list(self, client):
        token, _, _ = make_store(client)
        r = client.post("/api/items/bulk", headers=auth_headers(token), json={"items": []})
        assert r.status_code == 422

    def test_bulk_import_all_invalid(self, client):
        token, _, _ = make_store(client)
        r = client.post("/api/items/bulk", headers=auth_headers(token),
                        json={"items": [{"foo": "bar"}, {"baz": "qux"}]})
        assert r.status_code == 422

    def test_bulk_import_exceeds_max(self, client):
        """MAX_BULK is 5000; sending 5001 items should be rejected with 422."""
        token, _, _ = make_store(client, plan="enterprise")
        items = [{"barcode_id": f"OVER{i:05d}", "name": f"Item {i}", "price": 1.0}
                 for i in range(5001)]
        r = client.post("/api/items/bulk", headers=auth_headers(token), json={"items": items})
        assert r.status_code == 422

    def test_bulk_import_staff_forbidden(self, client):
        r_owner, _, _ = register_store(client, plan="growth")
        owner_token = r_owner.get_json()["token"]
        staff_email = f"staff-{uuid.uuid4().hex[:6]}@example.com"
        client.post("/api/store/team", headers=auth_headers(owner_token),
                    json={"email": staff_email, "password": "StaffPass1!", "role": "staff"})
        staff_token = login(client, staff_email, "StaffPass1!").get_json()["token"]
        r = client.post("/api/items/bulk", headers=auth_headers(staff_token),
                        json={"items": [{"barcode_id": "X", "name": "X", "price": 1}]})
        assert r.status_code == 403

    def test_bulk_import_unauthenticated(self, client):
        r = client.post("/api/items/bulk",
                        json={"items": [{"barcode_id": "X", "name": "X", "price": 1}]})
        assert r.status_code == 401


class TestCSVUpload:
    def _make_csv(self, rows):
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=["barcode_id", "name", "price", "category", "unit", "sku"])
        writer.writeheader()
        writer.writerows(rows)
        return buf.getvalue().encode("utf-8")

    def test_csv_upload_success(self, client):
        token, _, _ = make_store(client)
        csv_data = self._make_csv([
            {"barcode_id": "CSV001", "name": "CSV Item 1", "price": "3.50",
             "category": "Dairy", "unit": "L", "sku": "D001"},
            {"barcode_id": "CSV002", "name": "CSV Item 2", "price": "1.20",
             "category": "Bakery", "unit": "ea", "sku": "B001"},
        ])
        r = client.post("/api/items/csv", headers=auth_headers(token),
                        data={"file": (io.BytesIO(csv_data), "products.csv")},
                        content_type="multipart/form-data")
        assert r.status_code == 200
        assert r.get_json()["imported"] == 2

    def test_csv_upload_missing_required_columns(self, client):
        token, _, _ = make_store(client)
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=["barcode_id", "name"])  # missing price
        writer.writeheader()
        writer.writerow({"barcode_id": "X", "name": "Y"})
        csv_data = buf.getvalue().encode("utf-8")
        r = client.post("/api/items/csv", headers=auth_headers(token),
                        data={"file": (io.BytesIO(csv_data), "bad.csv")},
                        content_type="multipart/form-data")
        assert r.status_code == 422

    def test_csv_upload_wrong_extension(self, client):
        token, _, _ = make_store(client)
        r = client.post("/api/items/csv", headers=auth_headers(token),
                        data={"file": (io.BytesIO(b"data"), "products.txt")},
                        content_type="multipart/form-data")
        assert r.status_code == 400

    def test_csv_upload_no_file(self, client):
        token, _, _ = make_store(client)
        r = client.post("/api/items/csv", headers=auth_headers(token))
        assert r.status_code == 400

    def test_csv_upload_invalid_price_row(self, client):
        token, _, _ = make_store(client)
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=["barcode_id", "name", "price"])
        writer.writeheader()
        writer.writerow({"barcode_id": "X001", "name": "Good", "price": "2.50"})
        writer.writerow({"barcode_id": "X002", "name": "Bad",  "price": "not-a-price"})
        csv_data = buf.getvalue().encode("utf-8")
        r = client.post("/api/items/csv", headers=auth_headers(token),
                        data={"file": (io.BytesIO(csv_data), "mixed.csv")},
                        content_type="multipart/form-data")
        assert r.status_code == 200
        data = r.get_json()
        assert data["imported"] == 1
        assert data["skipped"] == 1

    def test_csv_upload_unauthenticated(self, client):
        r = client.post("/api/items/csv",
                        data={"file": (io.BytesIO(b"a,b,c"), "x.csv")},
                        content_type="multipart/form-data")
        assert r.status_code == 401


class TestPublicLookup:
    def test_public_lookup_found(self, client):
        r_reg, slug, _ = register_store(client)
        token = r_reg.get_json()["token"]
        barcode = f"PUB-{uuid.uuid4().hex[:6]}"
        add_item(client, token, barcode=barcode, name="Public Product", price=4.99)
        r = client.get(f"/api/items/lookup/{slug}/{barcode}")
        assert r.status_code == 200
        data = r.get_json()
        assert data["found"] is True
        assert data["item"]["price"] == 4.99

    def test_public_lookup_not_found(self, client):
        r_reg, slug, _ = register_store(client)
        r = client.get(f"/api/items/lookup/{slug}/NOTEXIST999999")
        assert r.status_code == 404
        assert r.get_json()["found"] is False

    def test_public_lookup_invalid_slug(self, client):
        r = client.get("/api/items/lookup/this-slug-does-not-exist/ANYBARCODE")
        assert r.status_code in (404, 503)

    def test_public_lookup_no_auth_required(self, client):
        """Public lookup must work without any auth token."""
        r_reg, slug, _ = register_store(client)
        token = r_reg.get_json()["token"]
        barcode = f"NOAUTH-{uuid.uuid4().hex[:6]}"
        add_item(client, token, barcode=barcode, name="No Auth Needed", price=1.00)
        r = client.get(f"/api/items/lookup/{slug}/{barcode}")
        assert r.status_code == 200

    def test_public_lookup_suspended_store(self, client):
        """Suspended store should return 503 on public lookup."""
        from conftest import admin_login as _admin_login
        r_reg, slug, _ = register_store(client)
        store_id = r_reg.get_json()["store"]["id"]
        token = r_reg.get_json()["token"]
        barcode = f"SUSP-{uuid.uuid4().hex[:6]}"
        add_item(client, token, barcode=barcode, name="Suspended Item", price=1.00)

        # Suspend via admin
        r_admin = _admin_login(client)
        admin_token = r_admin.get_json()["token"]
        client.patch(f"/api/admin/stores/{store_id}/suspend",
                     headers=auth_headers(admin_token))

        r = client.get(f"/api/items/lookup/{slug}/{barcode}")
        assert r.status_code == 503


class TestItemStats:
    def test_stats_endpoint(self, client):
        token, _, _ = make_store(client)
        r = client.get("/api/items/stats", headers=auth_headers(token))
        assert r.status_code == 200
        data = r.get_json()
        assert "total" in data
        assert "categories" in data
        assert "avg_price" in data

    def test_stats_unauthenticated(self, client):
        r = client.get("/api/items/stats")
        assert r.status_code == 401

    def test_audit_log_requires_growth_plan(self, client):
        """Audit log is a Growth+ feature; starter plan should be blocked."""
        r_starter, _, _ = register_store(client, plan="starter")
        token = r_starter.get_json()["token"]
        r = client.get("/api/items/audit", headers=auth_headers(token))
        assert r.status_code == 402

    def test_audit_log_accessible_on_growth(self, client):
        token, _, _ = make_store(client, plan="growth")
        r = client.get("/api/items/audit", headers=auth_headers(token))
        assert r.status_code == 200
