import json
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.models import AuditLog, Customer, Product, Supplier


def money(v) -> Decimal:
    return Decimal(v).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def audit(db: Session, business_id: int, user_id: str, action: str, entity: str, entity_id=None, **detail):
    db.add(AuditLog(business_id=business_id, user_id=user_id, action=action, entity=entity,
                    entity_id=entity_id, detail=json.dumps(detail, default=str)))


def get_owned(db: Session, model, business_id: int, obj_id: int, lock: bool = False):
    """Fetch a row only if it belongs to the business (tenant isolation)."""
    q = select(model).where(model.id == obj_id, model.business_id == business_id)
    if lock:
        q = q.with_for_update()
    obj = db.scalar(q)
    if not obj:
        raise DomainError(404, f"{model.__name__} {obj_id} not found")
    return obj


def check_refs(db, business_id, supplier_id=None, customer_id=None):
    if supplier_id:
        get_owned(db, Supplier, business_id, supplier_id)
    if customer_id:
        get_owned(db, Customer, business_id, customer_id)
