from sqlalchemy import case

from ..common import ZERO, ApiError, d, notify
from ..models import InventoryTxn, Product


def fmt_qty(v) -> str:
    s = f"{d(v):.3f}".rstrip("0").rstrip(".")
    return s or "0"


def effective_min(product, business):
    return d(product.min_stock) if d(product.min_stock) > 0 else d(business.low_stock_threshold)


def stock_status(product, business) -> str:
    stock = d(product.current_stock)
    if stock <= 0:
        return "out"
    return "low" if stock <= effective_min(product, business) else "ok"


def eff_min_expr(business):
    return case((Product.min_stock > 0, Product.min_stock), else_=business.low_stock_threshold)


def lock_product(db, business_id, product_id) -> Product:
    p = (db.query(Product).filter(Product.id == product_id, Product.business_id == business_id,
                                  Product.deleted_at.is_(None)).with_for_update().first())
    if not p:
        raise ApiError(404, "product_not_found", "Product not found.")
    return p


def move_stock(db, ctx, product, delta, kind, reason=None, ref_type=None, ref_id=None, unit_cost=None):
    """The ONLY place that changes Product.current_stock. Caller must hold a row lock (lock_product)
    and commit; everything runs in the caller's transaction so partial updates are impossible."""
    delta = d(delta)
    new = d(product.current_stock) + delta
    if new < 0:
        raise ApiError(409, "insufficient_stock",
                       f"Insufficient stock for {product.name}: available {fmt_qty(product.current_stock)}, "
                       f"requested {fmt_qty(-delta)}.")
    product.current_stock = new
    txn = InventoryTxn(business_id=ctx.business_id, product_id=product.id, kind=kind, quantity=delta,
                       balance_after=new, reason=reason, ref_type=ref_type, ref_id=ref_id, unit_cost=unit_cost,
                       created_by=ctx.user.id)
    db.add(txn)
    status = stock_status(product, ctx.business)
    if status == "out":
        notify(db, ctx.business_id, "out_of_stock", f"Out of stock: {product.name}",
               f"{product.name} ({product.sku}) is out of stock.", "product", product.id, f"oos:{product.id}")
    elif status == "low":
        notify(db, ctx.business_id, "low_stock", f"Low stock: {product.name}",
               f"Only {fmt_qty(new)} {product.unit} left of {product.name} ({product.sku}).", "product",
               product.id, f"low:{product.id}")
    return txn
