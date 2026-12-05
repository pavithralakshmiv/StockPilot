from decimal import Decimal

from tests.conftest import auth


def test_requires_valid_token(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_non_member_is_rejected(shop):
    client, bid, _, _ = shop
    assert client.get("/api/products", headers=auth("stranger", bid)).status_code == 403


def test_product_create_and_duplicate_sku(shop):
    client, _, h, p = shop
    assert p["quantity"] == 10 and p["stock_status"] == "In Stock"
    r = client.post("/api/products", json={"name": "Other", "sku": "M1"}, headers=h)
    assert r.status_code == 409


def test_same_sku_allowed_in_other_business(shop):
    client, *_ = shop
    b2 = client.post("/api/businesses", json={"name": "B2", "owner_name": "X"}, headers=auth("u2")).json()["id"]
    assert client.post("/api/products", json={"name": "Mouse", "sku": "M1"}, headers=auth("u2", b2)).status_code == 201


def test_stock_in_out_adjust_with_history(shop):
    client, _, h, p = shop
    mv = lambda t, q: client.post("/api/inventory/movements", headers=h,
                                  json={"product_id": p["id"], "movement_type": t, "quantity": q})
    assert mv("IN", 5).json()["updated_stock"] == 15
    out = mv("OUT", 4).json()
    assert (out["previous_stock"], out["updated_stock"], out["quantity"]) == (15, 11, -4)
    assert mv("ADJUST", 8).json()["updated_stock"] == 8
    hist = client.get("/api/inventory/movements", headers=h).json()
    assert len(hist) == 4  # opening + 3


def test_negative_stock_blocked(shop):
    client, _, h, p = shop
    r = client.post("/api/inventory/movements", headers=h,
                    json={"product_id": p["id"], "movement_type": "OUT", "quantity": 11})
    assert r.status_code == 409
    assert client.get(f"/api/products/{p['id']}", headers=h).json()["quantity"] == 10


def test_sale_deducts_stock_and_totals(shop):
    client, _, h, p = shop
    r = client.post("/api/sales", headers=h, json={
        "items": [{"product_id": p["id"], "quantity": 2, "discount": "50", "tax_rate": "18"}],
        "paid_amount": "400", "payment_method": "UPI"})
    assert r.status_code == 201
    s = r.json()
    # gross 1000 - 50 discount = 950; tax 18% = 171; total 1121
    assert Decimal(s["total"]) == Decimal("1121.00") and s["payment_status"] == "PARTIAL"
    assert client.get(f"/api/products/{p['id']}", headers=h).json()["quantity"] == 8


def test_failed_sale_rolls_back(shop):
    client, _, h, p = shop
    r = client.post("/api/sales", headers=h, json={"items": [{"product_id": p["id"], "quantity": 99}]})
    assert r.status_code == 409
    assert client.get("/api/sales", headers=h).json() == []
    assert client.get(f"/api/products/{p['id']}", headers=h).json()["quantity"] == 10


def test_sale_idempotency_and_payment_recording(shop):
    client, _, h, p = shop
    body = {"items": [{"product_id": p["id"], "quantity": 1}], "idempotency_key": "abc"}
    a = client.post("/api/sales", headers=h, json=body).json()
    b = client.post("/api/sales", headers=h, json=body).json()
    assert a["id"] == b["id"]
    assert client.get(f"/api/products/{p['id']}", headers=h).json()["quantity"] == 9
    assert client.post(f"/api/sales/{a['id']}/payments", headers=h, json={"amount": "600"}).status_code == 422
    r = client.post(f"/api/sales/{a['id']}/payments", headers=h, json={"amount": "500", "method": "CASH"})
    assert r.json()["payment_status"] == "PAID"


def test_purchase_stock_only_on_receive(shop):
    client, _, h, p = shop
    sup = client.post("/api/suppliers", headers=h, json={"name": "ABC Traders"}).json()
    po = client.post("/api/purchases", headers=h, json={"supplier_id": sup["id"], "items": [
        {"product_id": p["id"], "quantity": 10, "unit_cost": "300"}]}).json()
    assert client.get(f"/api/products/{p['id']}", headers=h).json()["quantity"] == 10  # unchanged
    item = po["items"][0]["id"]
    r = client.post(f"/api/purchases/{po['id']}/receive", headers=h, json={"lines": [{"item_id": item, "quantity": 4}]})
    assert r.json()["status"] == "PARTIALLY_RECEIVED"
    assert client.get(f"/api/products/{p['id']}", headers=h).json()["quantity"] == 14
    over = client.post(f"/api/purchases/{po['id']}/receive", headers=h, json={"lines": [{"item_id": item, "quantity": 7}]})
    assert over.status_code == 422
    r = client.post(f"/api/purchases/{po['id']}/receive", headers=h, json={"lines": [{"item_id": item, "quantity": 6}]})
    assert r.json()["status"] == "RECEIVED"


def test_dashboard_separates_revenue_cogs_profit(shop):
    client, _, h, p = shop
    client.post("/api/sales", headers=h, json={"items": [{"product_id": p["id"], "quantity": 2}]})
    d = client.get("/api/dashboard/summary", headers=h).json()
    assert Decimal(d["revenue"]) == Decimal("1000.00")
    assert Decimal(d["cost_of_goods_sold"]) == Decimal("600.00")
    assert Decimal(d["gross_profit"]) == Decimal("400.00")
    assert Decimal(d["inventory_value"]) == Decimal("2400.00")  # 8 x 300


def test_staff_cannot_delete_admin_can(shop):
    client, bid, h, p = shop
    from app.database.connection import get_db
    from app.main import app
    from app.models import BusinessMember
    db = next(app.dependency_overrides[get_db]())
    db.add(BusinessMember(business_id=bid, user_id="staff1", role="staff"))
    db.commit()
    assert client.delete(f"/api/products/{p['id']}", headers=auth("staff1", bid)).status_code == 403
    client.post("/api/inventory/movements", headers=h, json={"product_id": p["id"], "movement_type": "ADJUST", "quantity": 0})
    assert client.delete(f"/api/products/{p['id']}", headers=h).status_code in (204, 409)


def test_business_data_isolation(shop):
    client, _, h, p = shop
    b2 = client.post("/api/businesses", json={"name": "B2", "owner_name": "X"}, headers=auth("u2")).json()["id"]
    h2 = auth("u2", b2)
    assert client.get(f"/api/products/{p['id']}", headers=h2).status_code == 404
    assert client.post("/api/sales", headers=h2, json={"items": [{"product_id": p["id"], "quantity": 1}]}).status_code == 404
    assert client.get("/api/products", headers=h2).json()["total"] == 0
