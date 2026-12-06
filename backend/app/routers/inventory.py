import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..common import ApiError, audit, d, ser
from ..database import get_db
from ..deps import Ctx, get_ctx, need
from ..models import InventoryTxn, Product
from ..schemas import AdjustIn, StockMoveIn
from ..services.stock import eff_min_expr, lock_product, move_stock, stock_status

router = APIRouter(prefix="/api/inventory", tags=["inventory"])


@router.get("/overview")
def overview(q: Optional[str] = None, status: Optional[str] = Query(None, pattern="^(low|out|ok)$"),
             limit: int = Query(25, ge=1, le=200), offset: int = Query(0, ge=0),
             ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    live = [Product.business_id == ctx.business_id, Product.deleted_at.is_(None)]
    eff = eff_min_expr(ctx.business)
    summ = db.query(func.coalesce(func.sum(Product.current_stock), 0),
                    func.coalesce(func.sum(Product.current_stock * Product.purchase_price), 0),
                    func.coalesce(func.sum(Product.current_stock * Product.selling_price), 0)).filter(*live).one()
    f = list(live)
    if q:
        like = f"%{q.lower()}%"
        f.append(or_(func.lower(Product.name).like(like), func.lower(Product.sku).like(like)))
    if status == "out":
        f.append(Product.current_stock <= 0)
    elif status == "low":
        f += [Product.current_stock > 0, Product.current_stock <= eff]
    elif status == "ok":
        f.append(Product.current_stock > eff)
    base = db.query(Product).filter(*f)
    rows = base.order_by(Product.name).limit(limit).offset(offset).all()
    return dict(total=base.count(), summary=dict(units=summ[0], cost_value=summ[1], retail_value=summ[2],
                low=db.query(Product).filter(*live, Product.is_active.is_(True), Product.current_stock > 0, Product.current_stock <= eff).count(),
                out=db.query(Product).filter(*live, Product.is_active.is_(True), Product.current_stock <= 0).count()),
                items=[ser(p, stock_status=stock_status(p, ctx.business), stock_value=d(p.current_stock) * d(p.purchase_price),
                           category_name=p.category.name if p.category else None) for p in rows])


@router.get("/transactions")
def transactions(product_id: Optional[uuid.UUID] = None, kind: Optional[str] = Query(None, pattern="^(in|out|adjustment)$"),
                 q: Optional[str] = None, start: Optional[date] = None, end: Optional[date] = None,
                 limit: int = Query(25, ge=1, le=200), offset: int = Query(0, ge=0),
                 ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    base = db.query(InventoryTxn).join(Product, Product.id == InventoryTxn.product_id).filter(InventoryTxn.business_id == ctx.business_id)
    if product_id:
        base = base.filter(InventoryTxn.product_id == product_id)
    if kind:
        base = base.filter(InventoryTxn.kind == kind)
    if q:
        like = f"%{q.lower()}%"
        base = base.filter(or_(func.lower(Product.name).like(like), func.lower(Product.sku).like(like), func.lower(InventoryTxn.reason).like(like)))
    if start:
        base = base.filter(func.date(InventoryTxn.created_at) >= start)
    if end:
        base = base.filter(func.date(InventoryTxn.created_at) <= end)
    rows = base.order_by(InventoryTxn.created_at.desc()).limit(limit).offset(offset).all()
    return dict(total=base.count(), items=[ser(t, product_name=t.product.name, sku=t.product.sku, unit=t.product.unit) for t in rows])


def _active(p):
    if not p.is_active:
        raise ApiError(409, "product_inactive", f"{p.name} is inactive.")


@router.post("/stock-in", status_code=201)
def stock_in(data: StockMoveIn, ctx: Ctx = Depends(need("inventory.write")), db: Session = Depends(get_db)):
    p = lock_product(db, ctx.business_id, data.product_id)
    t = move_stock(db, ctx, p, data.quantity, "in", data.reason or "Manual stock in", "manual", None, data.unit_cost)
    audit(db, ctx, "stock_in", "product", p.id, {"qty": str(data.quantity)})
    db.commit()
    return ser(t, balance=p.current_stock)


@router.post("/stock-out", status_code=201)
def stock_out(data: StockMoveIn, ctx: Ctx = Depends(need("inventory.write")), db: Session = Depends(get_db)):
    p = lock_product(db, ctx.business_id, data.product_id)
    t = move_stock(db, ctx, p, -data.quantity, "out", data.reason or "Manual stock out", "manual")
    audit(db, ctx, "stock_out", "product", p.id, {"qty": str(data.quantity)})
    db.commit()
    return ser(t, balance=p.current_stock)


@router.post("/adjust", status_code=201)
def adjust(data: AdjustIn, ctx: Ctx = Depends(need("inventory.write")), db: Session = Depends(get_db)):
    p = lock_product(db, ctx.business_id, data.product_id)
    delta = data.new_quantity - d(p.current_stock)
    if delta == 0:
        raise ApiError(422, "no_change", "The counted quantity equals the current stock; nothing to adjust.")
    t = move_stock(db, ctx, p, delta, "adjustment", data.reason, "manual")
    audit(db, ctx, "adjust", "product", p.id, {"from": str(t.balance_after - delta), "to": str(data.new_quantity)})
    db.commit()
    return ser(t, balance=p.current_stock)
