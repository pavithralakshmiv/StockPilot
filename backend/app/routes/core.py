from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.core.permissions import Ctx, get_ctx, require_admin
from app.core.security import verify_token
from app.database.connection import get_db
from app.models import (Business, BusinessMember, InventoryTransaction, Notification, Product)
from app.schemas import (BusinessCreate, MovementIn, MovementOut, ProductCreate, ProductOut, ProductUpdate)
from app.services import dashboard
from app.services.common import audit, check_refs, get_owned
from app.services.inventory import apply_movement

router = APIRouter()


@router.post("/businesses", status_code=201)
def create_business(data: BusinessCreate, user_id: str = Depends(verify_token), db: Session = Depends(get_db)):
    b = Business(name=data.name, business_type=data.business_type)
    db.add(b)
    db.flush()
    db.add(BusinessMember(business_id=b.id, user_id=user_id, full_name=data.owner_name, role="admin"))
    audit(db, b.id, user_id, "BUSINESS_CREATED", "business", b.id)
    db.commit()
    return {"id": b.id, "name": b.name}


@router.get("/me")
def me(user_id: str = Depends(verify_token), db: Session = Depends(get_db)):
    rows = db.execute(select(BusinessMember, Business).join(Business, Business.id == BusinessMember.business_id)
                      .where(BusinessMember.user_id == user_id, BusinessMember.is_active.is_(True))).all()
    return {"user_id": user_id,
            "businesses": [{"id": b.id, "name": b.name, "role": m.role} for m, b in rows]}


# ---- products
@router.get("/products")
def list_products(q: str | None = None, category: str | None = None, status: str | None = None,
                  sort: str = "name", page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                  ctx: Ctx = Depends(get_ctx)):
    stmt = select(Product).where(Product.business_id == ctx.business.id)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(Product.name.ilike(like) | Product.sku.ilike(like) | Product.barcode.ilike(like))
    if category:
        stmt = stmt.where(Product.category == category)
    if status == "out":
        stmt = stmt.where(Product.quantity <= 0)
    elif status == "low":
        stmt = stmt.where(Product.quantity > 0, Product.quantity <= Product.min_stock)
    elif status == "in":
        stmt = stmt.where(Product.quantity > Product.min_stock)
    col = {"name": Product.name, "price": Product.selling_price, "stock": Product.quantity,
           "created": Product.created_at}.get(sort, Product.name)
    total = ctx.db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = ctx.db.scalars(stmt.order_by(col).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [ProductOut.model_validate(r) for r in rows], "total": total, "page": page}


@router.post("/products", response_model=ProductOut, status_code=201)
def create_product(data: ProductCreate, ctx: Ctx = Depends(get_ctx)):
    check_refs(ctx.db, ctx.business.id, supplier_id=data.supplier_id)
    p = Product(business_id=ctx.business.id, quantity=0, **data.model_dump(exclude={"opening_quantity"}))
    ctx.db.add(p)
    try:
        ctx.db.flush()
    except IntegrityError:
        ctx.db.rollback()
        raise DomainError(409, f"SKU '{data.sku}' already exists in this business")
    if data.opening_quantity:
        apply_movement(ctx.db, ctx.business, p, "IN", data.opening_quantity, ctx.user_id, "Opening stock")
    audit(ctx.db, ctx.business.id, ctx.user_id, "PRODUCT_CREATED", "product", p.id)
    ctx.db.commit()
    return p


@router.get("/products/{pid}", response_model=ProductOut)
def get_product(pid: int, ctx: Ctx = Depends(get_ctx)):
    return get_owned(ctx.db, Product, ctx.business.id, pid)


@router.put("/products/{pid}", response_model=ProductOut)
def update_product(pid: int, data: ProductUpdate, ctx: Ctx = Depends(get_ctx)):
    p = get_owned(ctx.db, Product, ctx.business.id, pid)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    try:
        ctx.db.commit()
    except IntegrityError:
        ctx.db.rollback()
        raise DomainError(409, "SKU already exists in this business")
    return p


@router.delete("/products/{pid}", status_code=204)
def delete_product(pid: int, ctx: Ctx = Depends(require_admin)):
    p = get_owned(ctx.db, Product, ctx.business.id, pid)
    has_history = ctx.db.scalar(select(func.count()).select_from(InventoryTransaction)
                                .where(InventoryTransaction.product_id == pid))
    if has_history and p.quantity != 0:
        raise DomainError(409, "Product still has stock; adjust to zero before deleting")
    audit(ctx.db, ctx.business.id, ctx.user_id, "PRODUCT_DELETED", "product", pid)
    ctx.db.delete(p)
    try:
        ctx.db.commit()
    except IntegrityError:
        ctx.db.rollback()
        raise DomainError(409, "Product is referenced by past transactions and cannot be deleted")


# ---- inventory
@router.post("/inventory/movements", response_model=MovementOut, status_code=201)
def move_stock(data: MovementIn, ctx: Ctx = Depends(get_ctx)):
    try:
        p = get_owned(ctx.db, Product, ctx.business.id, data.product_id, lock=True)
        txn = apply_movement(ctx.db, ctx.business, p, data.movement_type, data.quantity,
                             ctx.user_id, data.reason, data.reference)
        ctx.db.commit()
        return txn
    except Exception:
        ctx.db.rollback()
        raise


@router.get("/inventory/movements", response_model=list[MovementOut])
def movements(product_id: int | None = None, limit: int = Query(50, le=200), ctx: Ctx = Depends(get_ctx)):
    stmt = select(InventoryTransaction).where(InventoryTransaction.business_id == ctx.business.id)
    if product_id:
        stmt = stmt.where(InventoryTransaction.product_id == product_id)
    return ctx.db.scalars(stmt.order_by(InventoryTransaction.id.desc()).limit(limit)).all()


# ---- dashboard & notifications
@router.get("/dashboard/summary")
def dash(start: datetime | None = None, end: datetime | None = None, ctx: Ctx = Depends(get_ctx)):
    return dashboard.summary(ctx.db, ctx.business.id, start, end)


@router.get("/notifications")
def notifications(ctx: Ctx = Depends(get_ctx)):
    rows = ctx.db.scalars(select(Notification).where(Notification.business_id == ctx.business.id)
                          .order_by(Notification.id.desc()).limit(50)).all()
    return [{"id": n.id, "kind": n.kind, "message": n.message, "is_read": n.is_read, "created_at": n.created_at}
            for n in rows]


@router.post("/notifications/{nid}/read", status_code=204)
def mark_read(nid: int, ctx: Ctx = Depends(get_ctx)):
    get_owned(ctx.db, Notification, ctx.business.id, nid).is_read = True
    ctx.db.commit()
