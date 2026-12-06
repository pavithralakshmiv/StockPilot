import os
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..common import ApiError, audit, d, ser
from ..config import get_settings
from ..database import get_db
from ..deps import Ctx, get_ctx, need
from ..models import Category, InventoryTxn, Product
from ..schemas import CategoryIn, ProductBase, ProductCreate
from ..services import storage
from ..services.stock import eff_min_expr, lock_product, move_stock, stock_status

router = APIRouter(prefix="/api", tags=["catalog"])


# ---------- categories ----------
@router.get("/categories")
def list_categories(ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    counts = dict(db.query(Product.category_id, func.count(Product.id)).filter(
        Product.business_id == ctx.business_id, Product.deleted_at.is_(None)).group_by(Product.category_id).all())
    cats = db.query(Category).filter(Category.business_id == ctx.business_id).order_by(Category.name).all()
    return [ser(c, product_count=counts.get(c.id, 0)) for c in cats]


def _dup_cat(db, ctx, name, exclude=None):
    q = db.query(Category).filter(Category.business_id == ctx.business_id, func.lower(Category.name) == name.lower())
    if exclude:
        q = q.filter(Category.id != exclude)
    if q.first():
        raise ApiError(409, "duplicate_category", "A category with this name already exists.")


@router.post("/categories", status_code=201)
def create_category(data: CategoryIn, ctx: Ctx = Depends(need("products.write")), db: Session = Depends(get_db)):
    _dup_cat(db, ctx, data.name)
    c = Category(business_id=ctx.business_id, name=data.name)
    db.add(c)
    audit(db, ctx, "create", "category", None, {"name": data.name})
    db.commit()
    return ser(c, product_count=0)


@router.put("/categories/{cid}")
def update_category(cid: uuid.UUID, data: CategoryIn, ctx: Ctx = Depends(need("products.write")), db: Session = Depends(get_db)):
    c = db.query(Category).filter(Category.id == cid, Category.business_id == ctx.business_id).first()
    if not c:
        raise ApiError(404, "category_not_found", "Category not found.")
    _dup_cat(db, ctx, data.name, cid)
    c.name = data.name
    db.commit()
    return ser(c)


@router.delete("/categories/{cid}")
def delete_category(cid: uuid.UUID, ctx: Ctx = Depends(need("admin")), db: Session = Depends(get_db)):
    c = db.query(Category).filter(Category.id == cid, Category.business_id == ctx.business_id).first()
    if not c:
        raise ApiError(404, "category_not_found", "Category not found.")
    if db.query(Product.id).filter(Product.category_id == cid, Product.deleted_at.is_(None)).first():
        raise ApiError(409, "category_in_use", "This category still has products. Move or delete them first.")
    db.delete(c)
    db.commit()
    return {"ok": True}


# ---------- products ----------
def _category_ok(db, ctx, cid):
    if cid and not db.query(Category.id).filter(Category.id == cid, Category.business_id == ctx.business_id).first():
        raise ApiError(404, "category_not_found", "Category not found.")


def _sku_taken(db, ctx, sku, exclude=None):
    q = db.query(Product.id).filter(Product.business_id == ctx.business_id, func.lower(Product.sku) == sku.lower())
    if exclude:
        q = q.filter(Product.id != exclude)
    return q.first() is not None


def product_out(p, ctx):
    return ser(p, category_name=p.category.name if p.category else None, stock_status=stock_status(p, ctx.business),
               stock_value=d(p.current_stock) * d(p.purchase_price))


@router.get("/products")
def list_products(q: Optional[str] = None, category_id: Optional[uuid.UUID] = None,
                  status: Optional[str] = Query(None, pattern="^(active|inactive|low|out|ok)$"),
                  limit: int = Query(25, ge=1, le=200), offset: int = Query(0, ge=0),
                  ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    f = [Product.business_id == ctx.business_id, Product.deleted_at.is_(None)]
    if q:
        like = f"%{q.lower()}%"
        f.append(or_(func.lower(Product.name).like(like), func.lower(Product.sku).like(like), func.lower(Product.barcode).like(like)))
    if category_id:
        f.append(Product.category_id == category_id)
    eff = eff_min_expr(ctx.business)
    if status == "active":
        f.append(Product.is_active.is_(True))
    elif status == "inactive":
        f.append(Product.is_active.is_(False))
    elif status == "out":
        f.append(Product.current_stock <= 0)
    elif status == "low":
        f += [Product.current_stock > 0, Product.current_stock <= eff]
    elif status == "ok":
        f.append(Product.current_stock > eff)
    base = db.query(Product).filter(*f)
    total = base.count()
    rows = base.order_by(Product.name).limit(limit).offset(offset).all()
    return dict(items=[product_out(p, ctx) for p in rows], total=total)


@router.post("/products", status_code=201)
def create_product(data: ProductCreate, ctx: Ctx = Depends(need("products.write")), db: Session = Depends(get_db)):
    _category_ok(db, ctx, data.category_id)
    if _sku_taken(db, ctx, data.sku):
        raise ApiError(409, "duplicate_sku", f"SKU '{data.sku}' is already used by another product.")
    vals = data.model_dump(exclude={"opening_stock"})
    p = Product(business_id=ctx.business_id, current_stock=0, **vals)
    db.add(p)
    db.flush()
    if data.opening_stock > 0:
        move_stock(db, ctx, p, data.opening_stock, "in", "Opening stock", "product", p.id, unit_cost=p.purchase_price)
    audit(db, ctx, "create", "product", p.id, {"sku": p.sku})
    db.commit()
    return product_out(p, ctx)


def _get(db, ctx, pid):
    p = db.query(Product).filter(Product.id == pid, Product.business_id == ctx.business_id, Product.deleted_at.is_(None)).first()
    if not p:
        raise ApiError(404, "product_not_found", "Product not found.")
    return p


@router.get("/products/{pid}")
def get_product(pid: uuid.UUID, ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    p = _get(db, ctx, pid)
    txns = db.query(InventoryTxn).filter(InventoryTxn.product_id == pid, InventoryTxn.business_id == ctx.business_id).order_by(InventoryTxn.created_at.desc()).limit(50).all()
    return dict(**product_out(p, ctx), history=[ser(t) for t in txns])


@router.put("/products/{pid}")
def update_product(pid: uuid.UUID, data: ProductBase, ctx: Ctx = Depends(need("products.write")), db: Session = Depends(get_db)):
    """Stock is deliberately NOT editable here; use Inventory stock-in/out/adjust so every change is recorded."""
    p = _get(db, ctx, pid)
    _category_ok(db, ctx, data.category_id)
    if _sku_taken(db, ctx, data.sku, pid):
        raise ApiError(409, "duplicate_sku", f"SKU '{data.sku}' is already used by another product.")
    for k, v in data.model_dump().items():
        setattr(p, k, v)
    audit(db, ctx, "update", "product", p.id)
    db.commit()
    return product_out(p, ctx)


@router.delete("/products/{pid}")
def delete_product(pid: uuid.UUID, ctx: Ctx = Depends(need("admin")), db: Session = Depends(get_db)):
    p = lock_product(db, ctx.business_id, pid)
    if d(p.current_stock) != 0:
        raise ApiError(409, "has_stock", "This product still has stock. Adjust stock to zero first, or mark it inactive instead.")
    from ..common import utcnow
    p.deleted_at, p.is_active = utcnow(), False
    p.sku = f"{p.sku}~del-{str(p.id)[:8]}"  # frees the SKU; history is preserved
    audit(db, ctx, "delete", "product", p.id)
    db.commit()
    return {"ok": True}


@router.post("/products/{pid}/image")
def upload_image(pid: uuid.UUID, file: UploadFile = File(...), ctx: Ctx = Depends(need("products.write")), db: Session = Depends(get_db)):
    p = _get(db, ctx, pid)
    ext = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}.get(file.content_type)
    if not ext:
        raise ApiError(422, "bad_image", "Only JPEG, PNG or WebP images are allowed.")
    data = file.file.read(get_settings().max_upload_mb * 1024 * 1024 + 1)
    if len(data) > get_settings().max_upload_mb * 1024 * 1024:
        raise ApiError(422, "image_too_large", f"Image must be under {get_settings().max_upload_mb} MB.")
    p.image_url = storage.save_image(f"{ctx.business_id}/{p.id}-{uuid.uuid4().hex[:8]}.{ext}", data, file.content_type)
    db.commit()
    return product_out(p, ctx)
