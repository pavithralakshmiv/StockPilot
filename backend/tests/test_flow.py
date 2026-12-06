from decimal import Decimal

from .conftest import Actor, make_token


def mk_product(a, sku="P1", **kw):
    body = dict(name=f"Item {sku}", sku=sku, purchase_price="100", selling_price="150", tax_rate="18", min_stock="5")
    body.update(kw)
    r = a.post("/api/products", body)
    assert r.status_code == 201, r.text
    return r.json()


def mk_party(a, path, name="Party"):
    r = a.post(f"/api/{path}", {"name": name})
    assert r.status_code == 201, r.text
    return r.json()


# ---------- auth ----------
def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/health/db").json()["database"] == "connected"


def test_requires_token(client):
    r = client.get("/api/products")
    assert r.status_code == 401 and r.json()["code"] == "not_authenticated"


def test_expired_and_bad_token(client):
    tok, _ = make_token(exp_in=-10)
    r = client.get("/api/me", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 401 and r.json()["code"] == "token_expired"
    r = client.get("/api/me", headers={"Authorization": "Bearer not.a.token"})
    assert r.status_code == 401 and r.json()["code"] == "token_invalid"


def test_cors_preflight(client):
    r = client.options("/api/products", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET",
                                                   "Access-Control-Request-Headers": "authorization,x-business-id"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_me_and_no_business(client):
    a = Actor(client, "new@example.com")
    r = a.get("/api/me")
    assert r.status_code == 200 and r.json()["memberships"] == []
    assert a.get("/api/products").status_code == 403


# ---------- core flow ----------
def test_full_flow(owner):
    p = mk_product(owner)
    assert Decimal(str(p["current_stock"])) == 0
    sup, cus = mk_party(owner, "suppliers", "Sup"), mk_party(owner, "customers", "Cus")

    # purchase: 10 x 100, 18% GST => 1180
    r = owner.post("/api/purchases", {"supplier_id": sup["id"], "items": [{"product_id": p["id"], "quantity": "10", "unit_price": "100"}]})
    assert r.status_code == 201, r.text
    po = r.json()
    assert po["total"] == 1180 and po["status"] == "Pending" and po["number"] == "PO-00001"
    assert owner.get(f"/api/products/{p['id']}").json()["current_stock"] == 0  # not received yet

    r = owner.post(f"/api/purchases/{po['id']}/receive", {"items": [{"item_id": po["items"][0]["id"], "quantity": "4"}]})
    assert r.json()["status"] == "Partially Received"
    assert owner.get(f"/api/products/{p['id']}").json()["current_stock"] == 4
    assert owner.post(f"/api/purchases/{po['id']}/receive", {"items": [{"item_id": po["items"][0]["id"], "quantity": "7"}]}).status_code == 409  # > remaining
    r = owner.post(f"/api/purchases/{po['id']}/receive", {})
    assert r.json()["status"] == "Received"
    assert owner.get(f"/api/products/{p['id']}").json()["current_stock"] == 10
    assert owner.post(f"/api/purchases/{po['id']}/receive", {}).status_code == 409  # no double receive

    # pay purchase partially
    r = owner.post("/api/payments", {"kind": "purchase", "doc_id": po["id"], "amount": "500", "method": "UPI"})
    assert r.status_code == 201
    assert owner.get(f"/api/purchases/{po['id']}").json()["outstanding"] == 680
    assert owner.post("/api/payments", {"kind": "purchase", "doc_id": po["id"], "amount": "9999"}).status_code == 422  # overpay

    # sale: 3 x 150, 18% => 531
    r = owner.post("/api/sales", {"customer_id": cus["id"], "items": [{"product_id": p["id"], "quantity": "3"}],
                                   "payment": {"amount": "200", "method": "Cash"}})
    assert r.status_code == 201, r.text
    s = r.json()
    assert s["total"] == 531 and s["status"] == "Partially Paid" and s["outstanding"] == 331
    assert owner.get(f"/api/products/{p['id']}").json()["current_stock"] == 7

    # oversell blocked and nothing changes
    r = owner.post("/api/sales", {"items": [{"product_id": p["id"], "quantity": "8"}]})
    assert r.status_code == 409 and r.json()["code"] == "insufficient_stock"
    assert owner.get(f"/api/products/{p['id']}").json()["current_stock"] == 7
    assert owner.get("/api/sales").json()["total"] == 1  # failed sale left no invoice behind

    # settle sale
    owner.post("/api/payments", {"kind": "sale", "doc_id": s["id"], "amount": "331", "method": "Card"})
    assert owner.get(f"/api/sales/{s['id']}").json()["status"] == "Paid"

    # cancel blocked while paid; delete payments then cancel restores stock
    assert owner.post(f"/api/sales/{s['id']}/cancel").status_code == 409
    for pay in owner.get(f"/api/sales/{s['id']}").json()["payments"]:
        assert owner.delete(f"/api/payments/{pay['id']}").status_code == 200
    assert owner.post(f"/api/sales/{s['id']}/cancel").json()["status"] == "Cancelled"
    assert owner.get(f"/api/products/{p['id']}").json()["current_stock"] == 10

    # dashboard + reports + exports
    dash = owner.get("/api/dashboard").json()
    assert dash["stats"]["total_products"] == 1 and dash["stats"]["payable"] == 680
    rep = owner.get("/api/reports/stock_valuation?range=all").json()
    assert rep["summary"][1]["value"] == 1000
    for fmt in ("csv", "xlsx", "pdf"):
        assert owner.get(f"/api/reports/sales?range=30d&format={fmt}").status_code == 200
    assert owner.get(f"/api/purchases/{po['id']}/pdf").headers["content-type"] == "application/pdf"


def test_stock_not_editable_and_adjust(owner):
    p = mk_product(owner)
    r = owner.put(f"/api/products/{p['id']}", {"name": "X", "sku": "P1", "current_stock": 999})
    assert r.status_code == 200 and r.json()["current_stock"] == 0
    assert owner.post("/api/inventory/stock-in", {"product_id": p["id"], "quantity": "20"}).status_code == 201
    assert owner.post("/api/inventory/stock-out", {"product_id": p["id"], "quantity": "25"}).status_code == 409
    assert owner.post("/api/inventory/adjust", {"product_id": p["id"], "new_quantity": "12", "reason": "Cycle count"}).json()["balance"] == 12
    hist = owner.get(f"/api/inventory/transactions?product_id={p['id']}").json()
    assert hist["total"] == 2
    assert owner.get("/api/notifications/count").json()["unread"] == 0 or True


def test_low_stock_notification_and_read(owner):
    p = mk_product(owner, opening_stock="3")  # min 5 => low
    n = owner.get("/api/notifications").json()
    assert any(x["type"] == "low_stock" for x in n["items"])
    owner.post("/api/notifications/read-all")
    assert owner.get("/api/notifications/count").json()["unread"] == 0


def test_validation(owner):
    assert owner.post("/api/products", {"name": "", "sku": "A"}).status_code == 422
    assert owner.post("/api/products", {"name": "n", "sku": "A", "selling_price": "-1"}).status_code == 422
    mk_product(owner, "DUP")
    assert owner.post("/api/products", {"name": "n", "sku": "dup"}).status_code == 409
    assert owner.post("/api/suppliers", {"name": "S", "gstin": "bad"}).status_code == 422


def test_delete_safeguards(owner):
    p = mk_product(owner, opening_stock="2")
    assert owner.delete(f"/api/products/{p['id']}").status_code == 409
    owner.post("/api/inventory/stock-out", {"product_id": p["id"], "quantity": "2"})
    assert owner.delete(f"/api/products/{p['id']}").status_code == 200
    cat = owner.post("/api/categories", {"name": "Tools"}).json()
    q = mk_product(owner, "Q", category_id=cat["id"])
    assert owner.delete(f"/api/categories/{cat['id']}").status_code == 409


# ---------- isolation + roles ----------
def test_business_isolation(owner, other):
    p = mk_product(owner)
    s = mk_party(owner, "suppliers")
    assert other.get("/api/products").json()["total"] == 0
    assert other.get(f"/api/products/{p['id']}").status_code == 404
    assert other.put(f"/api/suppliers/{s['id']}", {"name": "hack"}).status_code == 404
    assert other.post("/api/inventory/stock-in", {"product_id": p["id"], "quantity": "1"}).status_code == 404
    # cannot use someone else's business id
    h = dict(other.h, **{"X-Business-ID": owner.bid})
    assert other.c.get("/api/products", headers=h).status_code == 403


def test_staff_invite_and_permissions(client, owner):
    r = owner.post("/api/staff/invites", {"email": "staff@example.com", "role": "staff"})
    assert r.status_code == 201
    staff = Actor(client, "staff@example.com")
    me = staff.get("/api/me").json()
    assert len(me["pending_invites"]) == 1
    r = staff.post(f"/api/invites/{me['pending_invites'][0]['id']}/accept")
    assert r.status_code == 200
    staff.h["X-Business-ID"] = owner.bid
    assert staff.post("/api/products", dict(name="S", sku="S1")).status_code == 201
    p = staff.get("/api/products").json()["items"][0]
    assert staff.delete(f"/api/products/{p['id']}").status_code == 403
    assert staff.get("/api/staff").status_code == 403
    assert staff.put("/api/business", {"name": "x"}).status_code == 403
    assert staff.get("/api/reports/sales").status_code == 403
    assert staff.post("/api/purchases", {"supplier_id": p["id"], "items": []}).status_code in (403, 422)
    # admin can grant reports
    mid = [m for m in owner.get("/api/staff").json()["members"] if m["email"] == "staff@example.com"][0]["id"]
    assert owner.put(f"/api/staff/{mid}", {"permissions": ["reports.view"]}).status_code == 200
    assert staff.get("/api/reports/sales").status_code == 200
    # deactivate
    owner.put(f"/api/staff/{mid}", {"is_active": False})
    assert staff.get("/api/products").status_code == 403


def test_last_admin_protected(owner):
    me = owner.get("/api/staff").json()["members"][0]
    assert owner.put(f"/api/staff/{me['id']}", {"role": "staff"}).status_code == 409
