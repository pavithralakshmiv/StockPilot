from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Product, PurchaseOrder, Sale, SaleItem
from app.services.common import money


def summary(db: Session, business_id: int, start: datetime | None, end: datetime | None) -> dict:
    end = end or datetime.now(timezone.utc)
    start = start or end - timedelta(days=30)
    sales = db.scalars(select(Sale).where(Sale.business_id == business_id,
                                          Sale.created_at >= start, Sale.created_at <= end)).all()
    purchases = db.scalars(select(PurchaseOrder).where(
        PurchaseOrder.business_id == business_id, PurchaseOrder.status != "CANCELLED",
        PurchaseOrder.created_at >= start, PurchaseOrder.created_at <= end)).all()
    revenue = sum((s.total - s.tax_total for s in sales), Decimal(0))  # net of tax
    cogs = db.scalar(select(func.coalesce(func.sum(SaleItem.quantity * SaleItem.cost_price), 0))
                     .join(Sale, Sale.id == SaleItem.sale_id)
                     .where(Sale.business_id == business_id, Sale.created_at >= start, Sale.created_at <= end))
    prods = db.scalars(select(Product).where(Product.business_id == business_id)).all()
    by_day = defaultdict(lambda: {"sales": Decimal(0), "purchases": Decimal(0)})
    for s in sales:
        by_day[s.created_at.date().isoformat()]["sales"] += s.total
    for p in purchases:
        by_day[p.created_at.date().isoformat()]["purchases"] += p.total
    categories = defaultdict(int)
    for p in prods:
        categories[p.category or "Uncategorised"] += 1
    return {
        "total_products": len(prods),
        "low_stock_count": sum(1 for p in prods if p.stock_status != "In Stock"),
        "inventory_value": money(sum((p.quantity * p.purchase_price for p in prods), Decimal(0))),
        "total_sales": money(sum((s.total for s in sales), Decimal(0))),
        "total_purchases": money(sum((p.total for p in purchases), Decimal(0))),
        "revenue": money(revenue),
        "cost_of_goods_sold": money(cogs),
        "gross_profit": money(revenue - Decimal(cogs)),  # revenue is NOT profit; expenses not modelled yet
        "unpaid_sales": money(sum((s.total - s.paid_amount for s in sales), Decimal(0))),
        "series": [{"date": d, **{k: float(v) for k, v in row.items()}} for d, row in sorted(by_day.items())],
        "categories": [{"name": k, "count": v} for k, v in categories.items()],
    }
