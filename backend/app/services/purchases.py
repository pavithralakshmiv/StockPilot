from ..common import ZERO, ApiError, audit, calc_lines, d, notify, pay_status, q2, ser, today_local
from ..models import Payment, Purchase, PurchaseItem, Supplier
from .payments import payment_out
from .lines import load_lines, next_number
from .stock import lock_product, move_stock


def _fill(po, comp, totals):
    po.items.clear()
    for c in comp:
        po.items.append(PurchaseItem(product_id=c["product"].id, position=c["position"], quantity=c["qty"],
                                     unit_price=q2(c["unit_price"]), discount=q2(c["discount"]),
                                     tax_rate=c["tax_rate"], line_total=c["line_total"]))
    for k, v in totals.items():
        setattr(po, k, v)


def _supplier(db, ctx, sid):
    s = db.query(Supplier).filter(Supplier.id == sid, Supplier.business_id == ctx.business_id,
                                  Supplier.deleted_at.is_(None)).first()
    if not s:
        raise ApiError(404, "supplier_not_found", "Supplier not found.")
    return s


def create_purchase(db, ctx, data):
    _supplier(db, ctx, data.supplier_id)
    comp, totals = calc_lines(load_lines(db, ctx, data.items, "purchase_price"), ctx.business.default_tax_rate)
    po = Purchase(business_id=ctx.business_id, supplier_id=data.supplier_id, number=next_number(db, ctx.business_id, "purchase"),
                  status=data.status, order_date=data.order_date or today_local(), due_date=data.due_date,
                  notes=data.notes, created_by=ctx.user.id)
    _fill(po, comp, totals)
    db.add(po)
    db.flush()
    audit(db, ctx, "create", "purchase", po.id, {"number": po.number, "total": str(po.total)})
    notify(db, ctx.business_id, "purchase", f"New purchase {po.number}", f"Total ₹{po.total}", "purchase", po.id)
    return po


def get_purchase(db, ctx, pid, lock=False):
    q = db.query(Purchase).filter(Purchase.id == pid, Purchase.business_id == ctx.business_id)
    if lock:
        q = q.with_for_update()
    po = q.first()
    if not po:
        raise ApiError(404, "purchase_not_found", "Purchase not found.")
    return po


def update_purchase(db, ctx, po, data):
    if po.status != "Draft":
        raise ApiError(409, "not_editable", "Only draft purchase orders can be edited.")
    _supplier(db, ctx, data.supplier_id)
    comp, totals = calc_lines(load_lines(db, ctx, data.items, "purchase_price"), ctx.business.default_tax_rate)
    po.supplier_id, po.notes, po.due_date = data.supplier_id, data.notes, data.due_date
    if data.order_date:
        po.order_date = data.order_date
    po.status = data.status
    _fill(po, comp, totals)
    audit(db, ctx, "update", "purchase", po.id)


def submit_purchase(db, ctx, po):
    if po.status != "Draft":
        raise ApiError(409, "invalid_status", "Only draft purchase orders can be submitted.")
    po.status = "Pending"
    audit(db, ctx, "submit", "purchase", po.id)


def receive_purchase(db, ctx, po, data):
    """Stock increases only here, only up to the ordered quantity (no double receiving)."""
    if po.status not in ("Pending", "Partially Received"):
        raise ApiError(409, "invalid_status", f"Cannot receive stock for a {po.status} purchase order.")
    by_id = {i.id: i for i in po.items}
    if data.items is None:
        todo = [(i, d(i.quantity) - d(i.received_qty)) for i in po.items if d(i.quantity) > d(i.received_qty)]
    else:
        todo = []
        for r in data.items:
            it = by_id.get(r.item_id)
            if not it:
                raise ApiError(404, "item_not_found", "Purchase item not found.")
            todo.append((it, d(r.quantity)))
    if not todo:
        raise ApiError(409, "nothing_to_receive", "Nothing left to receive on this purchase order.")
    for it, qty in sorted(todo, key=lambda t: str(t[0].product_id)):
        remaining = d(it.quantity) - d(it.received_qty)
        if qty > remaining:
            raise ApiError(409, "over_receive", f"Cannot receive {qty}; only {remaining} remaining on this line.")
        p = lock_product(db, ctx.business_id, it.product_id)
        move_stock(db, ctx, p, qty, "in", f"Purchase {po.number}", "purchase", po.id, unit_cost=it.unit_price)
        p.purchase_price = it.unit_price  # latest cost
        it.received_qty = d(it.received_qty) + qty
    po.status = "Received" if all(d(i.received_qty) >= d(i.quantity) for i in po.items) else "Partially Received"
    audit(db, ctx, "receive", "purchase", po.id, {"status": po.status})
    notify(db, ctx.business_id, "purchase", f"Stock received: {po.number}", po.status, "purchase", po.id)


def cancel_purchase(db, ctx, po):
    if po.status == "Cancelled":
        raise ApiError(409, "invalid_status", "Purchase order is already cancelled.")
    if any(d(i.received_qty) > 0 for i in po.items):
        raise ApiError(409, "has_received_stock", "Stock has already been received against this order, so it cannot be cancelled.")
    if d(po.paid_amount) > 0:
        raise ApiError(409, "has_payments", "Delete the recorded payments first, then cancel this order.")
    po.status = "Cancelled"
    audit(db, ctx, "cancel", "purchase", po.id)


def purchase_out(po, detail=False, payments=None):
    out = ser(po, supplier_name=po.supplier.name if po.supplier else None,
              outstanding=d(po.total) - d(po.paid_amount), payment_status=pay_status(po), item_count=len(po.items))
    if detail:
        out["supplier"] = ser(po.supplier) if po.supplier else None
        out["items"] = [ser(i, product_name=i.product.name, sku=i.product.sku, unit=i.product.unit,
                            remaining=d(i.quantity) - d(i.received_qty)) for i in po.items]
        out["payments"] = [payment_out(p) for p in (payments or [])]
    return out
