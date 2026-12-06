from collections import defaultdict
from datetime import timedelta

from sqlalchemy import func

from ..common import ZERO, d, q2, ser, today_local
from ..models import (Category, Customer, InventoryTxn, Product, Purchase, Sale, SaleItem, Supplier)
from .stock import eff_min_expr

VALID = ("Completed", "Partially Paid", "Paid")


def _sum(db, col, *filters):
    return d(db.query(func.coalesce(func.sum(col), 0)).filter(*filters).scalar())


def build_dashboard(db, biz, days=30):
    b, today = biz.id, today_local()
    start = today - timedelta(days=days - 1)
    month_start = today.replace(day=1)
    live = [Product.business_id == b, Product.deleted_at.is_(None), Product.is_active.is_(True)]
    sale_ok = [Sale.business_id == b, Sale.status.in_(VALID)]
    purch_ok = [Purchase.business_id == b, Purchase.status.notin_(["Draft", "Cancelled"])]
    eff = eff_min_expr(biz)

    low_q = db.query(Product).filter(*live, Product.current_stock > 0, Product.current_stock <= eff)
    out_q = db.query(Product).filter(*live, Product.current_stock <= 0)

    stats = dict(
        total_products=db.query(func.count(Product.id)).filter(*live).scalar(),
        total_stock=_sum(db, Product.current_stock, *live),
        inventory_value=q2(_sum(db, Product.current_stock * Product.purchase_price, *live)),
        total_suppliers=db.query(func.count(Supplier.id)).filter(Supplier.business_id == b, Supplier.deleted_at.is_(None)).scalar(),
        total_customers=db.query(func.count(Customer.id)).filter(Customer.business_id == b, Customer.deleted_at.is_(None)).scalar(),
        today_sales=_sum(db, Sale.total, *sale_ok, Sale.sale_date == today),
        month_sales=_sum(db, Sale.total, *sale_ok, Sale.sale_date >= month_start),
        month_purchases=_sum(db, Purchase.total, *purch_ok, Purchase.order_date >= month_start),
        period_sales=_sum(db, Sale.total, *sale_ok, Sale.sale_date >= start),
        period_purchases=_sum(db, Purchase.total, *purch_ok, Purchase.order_date >= start),
        receivable=_sum(db, Sale.total - Sale.paid_amount, *sale_ok),
        payable=_sum(db, Purchase.total - Purchase.paid_amount, *purch_ok),
        low_stock_count=low_q.count(), out_of_stock_count=out_q.count(),
    )

    series = {start + timedelta(days=i): dict(sales=ZERO, purchases=ZERO) for i in range(days)}
    for dt, tot in db.query(Sale.sale_date, Sale.total).filter(*sale_ok, Sale.sale_date >= start):
        if dt in series:
            series[dt]["sales"] += d(tot)
    for dt, tot in db.query(Purchase.order_date, Purchase.total).filter(*purch_ok, Purchase.order_date >= start):
        if dt in series:
            series[dt]["purchases"] += d(tot)
    daily = [dict(date=k, **v) for k, v in sorted(series.items())]

    months = []
    y, m = today.year, today.month
    for _ in range(6):
        months.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    months.reverse()
    first = today.replace(year=months[0][0], month=months[0][1], day=1)
    monthly = {k: dict(month=f"{k[0]}-{k[1]:02d}", sales=ZERO, purchases=ZERO) for k in months}
    for dt, tot in db.query(Sale.sale_date, Sale.total).filter(*sale_ok, Sale.sale_date >= first):
        if (dt.year, dt.month) in monthly:
            monthly[(dt.year, dt.month)]["sales"] += d(tot)
    for dt, tot in db.query(Purchase.order_date, Purchase.total).filter(*purch_ok, Purchase.order_date >= first):
        if (dt.year, dt.month) in monthly:
            monthly[(dt.year, dt.month)]["purchases"] += d(tot)

    top = (db.query(SaleItem.name, func.sum(SaleItem.quantity), func.sum(SaleItem.line_total))
           .join(Sale, Sale.id == SaleItem.sale_id).filter(*sale_ok, Sale.sale_date >= start)
           .group_by(SaleItem.product_id, SaleItem.name).order_by(func.sum(SaleItem.line_total).desc()).limit(5).all())

    dist = defaultdict(lambda: dict(units=ZERO, value=ZERO))
    for p in db.query(Product).filter(*live):
        key = p.category.name if p.category else "Uncategorized"
        dist[key]["units"] += d(p.current_stock)
        dist[key]["value"] += d(p.current_stock) * d(p.purchase_price)

    def short(model, rows):
        return rows

    recent_sales = [ser(s, customer_name=s.customer.name if s.customer else "Walk-in customer")
                    for s in db.query(Sale).filter(Sale.business_id == b, Sale.status != "Draft").order_by(Sale.created_at.desc()).limit(5)]
    recent_purchases = [ser(p, supplier_name=p.supplier.name if p.supplier else None)
                        for p in db.query(Purchase).filter(Purchase.business_id == b).order_by(Purchase.created_at.desc()).limit(5)]
    recent_txns = [ser(t, product_name=t.product.name) for t in
                   db.query(InventoryTxn).filter(InventoryTxn.business_id == b).order_by(InventoryTxn.created_at.desc()).limit(6)]
    low_items = [ser(p) for p in (out_q.order_by(Product.name).limit(3).all() + low_q.order_by(Product.current_stock).limit(5).all())][:6]

    return dict(days=days, stats=stats, daily=daily, monthly=list(monthly.values()),
                top_products=[dict(name=n, quantity=d(q), revenue=d(r)) for n, q, r in top],
                stock_distribution=[dict(category=k, **v) for k, v in sorted(dist.items(), key=lambda kv: -kv[1]["value"])],
                recent_sales=recent_sales, recent_purchases=recent_purchases, recent_transactions=recent_txns,
                low_stock_items=low_items)
