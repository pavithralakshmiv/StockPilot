from ..common import ZERO, ApiError, audit, calc_lines, d, notify, pay_status, q2, ser, today_local
from ..models import Customer, Sale, SaleItem
from .payments import payment_out
from .lines import load_lines, next_number
from .stock import lock_product, move_stock


def _customer(db, ctx, cid):
    if cid is None:
        return None
    c = db.query(Customer).filter(Customer.id == cid, Customer.business_id == ctx.business_id,
                                  Customer.deleted_at.is_(None)).first()
    if not c:
        raise ApiError(404, "customer_not_found", "Customer not found.")
    return c


def _fill(sale, comp, totals):
    sale.items.clear()
    for c in comp:
        p = c["product"]
        sale.items.append(SaleItem(product_id=p.id, position=c["position"], sku=p.sku, name=p.name,
                                   quantity=c["qty"], unit_price=q2(c["unit_price"]), cost_price=p.purchase_price,
                                   discount=q2(c["discount"]), tax_rate=c["tax_rate"], line_total=c["line_total"]))
    for k, v in totals.items():
        setattr(sale, k, v)


def _deduct(db, ctx, sale):
    need = {}
    for it in sale.items:
        need[it.product_id] = need.get(it.product_id, ZERO) + d(it.quantity)
    for pid in sorted(need, key=str):  # stable lock order avoids deadlocks
        p = lock_product(db, ctx.business_id, pid)
        move_stock(db, ctx, p, -need[pid], "out", f"Sale {sale.number}", "sale", sale.id)


def create_sale(db, ctx, data):
    _customer(db, ctx, data.customer_id)
    comp, totals = calc_lines(load_lines(db, ctx, data.items, "selling_price"), ctx.business.default_tax_rate)
    sale = Sale(business_id=ctx.business_id, customer_id=data.customer_id,
                number=next_number(db, ctx.business_id, "sale"), status="Draft",
                sale_date=data.sale_date or today_local(), due_date=data.due_date, notes=data.notes,
                created_by=ctx.user.id)
    _fill(sale, comp, totals)
    db.add(sale)
    db.flush()
    if data.status == "Completed":
        complete_sale(db, ctx, sale)
    audit(db, ctx, "create", "sale", sale.id, {"number": sale.number, "total": str(sale.total)})
    return sale


def get_sale(db, ctx, sid, lock=False):
    q = db.query(Sale).filter(Sale.id == sid, Sale.business_id == ctx.business_id)
    if lock:
        q = q.with_for_update()
    s = q.first()
    if not s:
        raise ApiError(404, "sale_not_found", "Sale not found.")
    return s


def update_sale(db, ctx, sale, data):
    if sale.status != "Draft":
        raise ApiError(409, "not_editable", "Only draft sales can be edited.")
    _customer(db, ctx, data.customer_id)
    comp, totals = calc_lines(load_lines(db, ctx, data.items, "selling_price"), ctx.business.default_tax_rate)
    sale.customer_id, sale.notes, sale.due_date = data.customer_id, data.notes, data.due_date
    if data.sale_date:
        sale.sale_date = data.sale_date
    _fill(sale, comp, totals)
    db.flush()
    if data.status == "Completed":
        complete_sale(db, ctx, sale)
    audit(db, ctx, "update", "sale", sale.id)


def complete_sale(db, ctx, sale):
    if sale.status != "Draft":
        raise ApiError(409, "invalid_status", "Only draft sales can be completed.")
    _deduct(db, ctx, sale)  # raises 409 if any line exceeds available stock -> whole transaction rolls back
    sale.status = "Completed"
    audit(db, ctx, "complete", "sale", sale.id)
    notify(db, ctx.business_id, "sale", f"New sale {sale.number}", f"Total ₹{sale.total}", "sale", sale.id)


def cancel_sale(db, ctx, sale):
    if sale.status == "Cancelled":
        raise ApiError(409, "invalid_status", "Sale is already cancelled.")
    if d(sale.paid_amount) > 0:
        raise ApiError(409, "has_payments", "Delete the recorded payments first, then cancel this sale.")
    if sale.status != "Draft":
        need = {}
        for it in sale.items:
            need[it.product_id] = need.get(it.product_id, ZERO) + d(it.quantity)
        for pid in sorted(need, key=str):
            p = lock_product(db, ctx.business_id, pid)
            move_stock(db, ctx, p, need[pid], "in", f"Sale {sale.number} cancelled", "sale", sale.id)
    sale.status = "Cancelled"
    audit(db, ctx, "cancel", "sale", sale.id)


def sale_out(sale, detail=False, payments=None):
    out = ser(sale, customer_name=sale.customer.name if sale.customer else "Walk-in customer",
              outstanding=d(sale.total) - d(sale.paid_amount), payment_status=pay_status(sale),
              item_count=len(sale.items))
    if detail:
        out["customer"] = ser(sale.customer) if sale.customer else None
        out["items"] = [ser(i, unit=i.product.unit if i.product else "") for i in sale.items]
        out["payments"] = [payment_out(p) for p in (payments or [])]
    return out
