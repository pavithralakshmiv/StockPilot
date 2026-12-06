from ..common import ApiError, audit, d, notify, q2, ser, today_local
from ..models import Payment, Purchase, Sale


def refresh_paid(db, doc, kind):
    col = Payment.sale_id if kind == "sale" else Payment.purchase_id
    from sqlalchemy import func
    paid = db.query(func.coalesce(func.sum(Payment.amount), 0)).filter(col == doc.id).scalar()
    doc.paid_amount = q2(paid)
    if kind == "sale" and doc.status in ("Completed", "Partially Paid", "Paid"):
        if d(doc.paid_amount) >= d(doc.total):
            doc.status = "Paid"
        elif d(doc.paid_amount) > 0:
            doc.status = "Partially Paid"
        else:
            doc.status = "Completed"


def record_payment(db, ctx, kind, doc_id, amount, method, reference=None, paid_on=None, notes=None):
    model = Sale if kind == "sale" else Purchase
    doc = db.query(model).filter(model.id == doc_id, model.business_id == ctx.business_id).with_for_update().first()
    if not doc:
        raise ApiError(404, "document_not_found", f"{kind.title()} not found.")
    if doc.status in ("Cancelled", "Draft"):
        raise ApiError(409, "invalid_status", f"Cannot record a payment on a {doc.status.lower()} {kind}.")
    amount = q2(amount)
    outstanding = d(doc.total) - d(doc.paid_amount)
    if amount > outstanding:
        raise ApiError(422, "overpayment", f"Payment exceeds the outstanding balance of ₹{outstanding}.")
    pay = Payment(business_id=ctx.business_id, kind=kind, amount=amount, method=method, reference=reference,
                  paid_on=paid_on or today_local(), notes=notes, created_by=ctx.user.id)
    if kind == "sale":
        pay.sale_id = doc.id
    else:
        pay.purchase_id = doc.id
    db.add(pay)
    db.flush()
    refresh_paid(db, doc, kind)
    audit(db, ctx, "payment", kind, doc.id, {"amount": str(amount), "method": method})
    notify(db, ctx.business_id, "payment", f"Payment {'received' if kind == 'sale' else 'made'}: ₹{amount}",
           f"{doc.number} via {method}", kind, doc.id)
    return pay


def delete_payment(db, ctx, pay):
    kind = pay.kind
    doc = db.get(Sale if kind == "sale" else Purchase, pay.sale_id if kind == "sale" else pay.purchase_id)
    db.delete(pay)
    db.flush()
    refresh_paid(db, doc, kind)
    audit(db, ctx, "delete_payment", kind, doc.id, {"amount": str(pay.amount)})


def payment_out(p):
    doc = p.sale if p.kind == "sale" else p.purchase
    party = None
    if doc is not None:
        party = (doc.customer.name if doc.customer else "Walk-in customer") if p.kind == "sale" else (doc.supplier.name if doc.supplier else None)
    return ser(p, doc_number=doc.number if doc else None, party_name=party,
               direction="received" if p.kind == "sale" else "paid")
