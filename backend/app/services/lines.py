from ..common import ApiError, ZERO, q2
from ..models import Business, Product


def next_number(db, business_id, kind: str) -> str:
    b = db.query(Business).filter(Business.id == business_id).with_for_update().one()
    if kind == "sale":
        b.invoice_seq = (b.invoice_seq or 0) + 1
        return f"{b.invoice_prefix}-{b.invoice_seq:05d}"
    b.po_seq = (b.po_seq or 0) + 1
    return f"{b.po_prefix}-{b.po_seq:05d}"


def load_lines(db, ctx, items, price_field):
    ids = {i.product_id for i in items}
    prods = {p.id: p for p in db.query(Product).filter(Product.business_id == ctx.business_id, Product.id.in_(ids),
                                                         Product.deleted_at.is_(None))}
    if len(prods) != len(ids):
        raise ApiError(404, "product_not_found", "One or more products were not found.")
    lines = []
    for pos, i in enumerate(items):
        p = prods[i.product_id]
        if not p.is_active:
            raise ApiError(409, "product_inactive", f"{p.name} is inactive and cannot be added.")
        price = i.unit_price if i.unit_price is not None else getattr(p, price_field)
        tax = i.tax_rate if i.tax_rate is not None else p.tax_rate
        lines.append(dict(product=p, position=pos, qty=i.quantity, unit_price=price, discount=i.discount, tax_rate=tax))
    return lines
