from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.models import Business, Product, PurchaseItem, PurchaseOrder
from app.schemas import PurchaseIn, ReceiveIn
from app.services.common import audit, check_refs, get_owned, money
from app.services.inventory import apply_movement


def create_purchase(db: Session, business: Business, user_id: str, data: PurchaseIn) -> PurchaseOrder:
    check_refs(db, business.id, supplier_id=data.supplier_id)
    n = db.scalar(select(func.count()).select_from(PurchaseOrder).where(PurchaseOrder.business_id == business.id)) or 0
    po = PurchaseOrder(business_id=business.id, supplier_id=data.supplier_id, po_number=f"PO-{n + 1:05d}")
    total = Decimal(0)
    for it in data.items:
        get_owned(db, Product, business.id, it.product_id)
        po.items.append(PurchaseItem(product_id=it.product_id, quantity=it.quantity,
                                     unit_cost=it.unit_cost, tax_rate=it.tax_rate))
        total += money(it.unit_cost * it.quantity * (1 + it.tax_rate / 100))
    po.total = total
    db.add(po)
    db.flush()
    audit(db, business.id, user_id, "PO_CREATED", "purchase", po.id, total=total)
    db.commit()
    return po


def receive(db: Session, business: Business, user_id: str, po_id: int, data: ReceiveIn) -> PurchaseOrder:
    """Stock increases only here, and only for the quantities actually received."""
    try:
        po = get_owned(db, PurchaseOrder, business.id, po_id, lock=True)
        if po.status in ("CANCELLED", "RECEIVED", "DRAFT"):
            raise DomainError(409, f"Cannot receive goods on a {po.status} order")
        by_id = {i.id: i for i in po.items}
        for line in data.lines:
            item = by_id.get(line.item_id)
            if not item:
                raise DomainError(404, f"Item {line.item_id} is not on this order")
            if item.received_quantity + line.quantity > item.quantity:
                raise DomainError(422, "Cannot receive more than ordered")
            p = get_owned(db, Product, business.id, item.product_id, lock=True)
            apply_movement(db, business, p, "IN", line.quantity, user_id, "Purchase received", po.po_number)
            item.received_quantity += line.quantity
        done = all(i.received_quantity >= i.quantity for i in po.items)
        po.status = "RECEIVED" if done else "PARTIALLY_RECEIVED"
        audit(db, business.id, user_id, "PO_RECEIVED", "purchase", po.id, status=po.status)
        db.commit()
        return po
    except Exception:
        db.rollback()
        raise
