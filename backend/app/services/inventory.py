from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.models import Business, InventoryTransaction, Notification, Product
from app.services.common import audit


def apply_movement(db: Session, business: Business, product: Product, mtype: str, qty: int,
                   user_id: str, reason: str | None = None, reference: str | None = None):
    """Single entry point for every stock change. Caller must hold a row lock on `product`
    (get_owned(..., lock=True)) and is responsible for commit/rollback."""
    if mtype in ("IN", "OUT") and qty <= 0:
        raise DomainError(422, "Quantity must be greater than zero")
    prev = product.quantity
    new = {"IN": prev + qty, "OUT": prev - qty, "ADJUST": qty}.get(mtype)
    if new is None:
        raise DomainError(422, "Unknown movement type")
    if new < 0 and not business.allow_negative_stock:
        raise DomainError(409, f"Insufficient stock for '{product.name}': {prev} available, {qty} requested")
    product.quantity = new
    txn = InventoryTransaction(business_id=business.id, product_id=product.id, movement_type=mtype,
                               quantity=new - prev, previous_stock=prev, updated_stock=new,
                               reason=reason, reference=reference, user_id=user_id)
    db.add(txn)
    if new < prev and new <= product.min_stock:
        kind = "OUT_OF_STOCK" if new <= 0 else "LOW_STOCK"
        db.add(Notification(business_id=business.id, kind=kind,
                            message=f"{product.name} ({product.sku}): {new} {product.unit} left"))
    audit(db, business.id, user_id, f"STOCK_{mtype}", "product", product.id, prev=prev, new=new, ref=reference)
    return txn
