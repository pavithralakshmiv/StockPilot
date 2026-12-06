"""Report builders. Each returns {title, columns[{key,label,type}], rows[dict], summary[{label,value,type}]}."""
from sqlalchemy import func

from ..common import ZERO, ApiError, d, q2
from ..models import (Customer, InventoryTxn, Payment, Product, Purchase, Sale, SaleItem, Supplier)
from .stock import effective_min, stock_status

VALID = ("Completed", "Partially Paid", "Paid")
REPORTS = ["sales", "purchases", "inventory", "profit_loss", "stock_valuation", "low_stock", "suppliers",
           "customers", "payments"]


def C(key, label, type_="text"):
    return {"key": key, "label": label, "type": type_}


def S(label, value, type_="money"):
    return {"label": label, "value": value, "type": type_}


def _sales(db, biz, start, end):
    q = db.query(Sale).filter(Sale.business_id == biz.id, Sale.status.in_(VALID))
    if start:
        q = q.filter(Sale.sale_date >= start)
    if end:
        q = q.filter(Sale.sale_date <= end)
    return q.order_by(Sale.sale_date, Sale.number).all()


def _purchases(db, biz, start, end):
    q = db.query(Purchase).filter(Purchase.business_id == biz.id, Purchase.status.notin_(["Draft", "Cancelled"]))
    if start:
        q = q.filter(Purchase.order_date >= start)
    if end:
        q = q.filter(Purchase.order_date <= end)
    return q.order_by(Purchase.order_date, Purchase.number).all()


def _doc_cols(party_label):
    return [C("date", "Date", "date"), C("number", "Number"), C("party", party_label), C("subtotal", "Subtotal", "money"),
            C("discount", "Discount", "money"), C("tax", "Tax", "money"), C("total", "Total", "money"),
            C("paid", "Paid", "money"), C("balance", "Balance", "money"), C("status", "Status")]


def _doc_rows(docs, date_attr, party_fn):
    return [dict(date=getattr(x, date_attr), number=x.number, party=party_fn(x), subtotal=x.subtotal,
                 discount=x.discount_total, tax=x.tax_total, total=x.total, paid=x.paid_amount,
                 balance=d(x.total) - d(x.paid_amount), status=x.status) for x in docs]


def _doc_summary(docs, label):
    tot = sum((d(x.total) for x in docs), ZERO)
    paid = sum((d(x.paid_amount) for x in docs), ZERO)
    return [S(f"Number of {label}", len(docs), "int"), S("Total", tot), S("Paid", paid), S("Outstanding", tot - paid)]


def sales_report(db, biz, start, end):
    docs = _sales(db, biz, start, end)
    return dict(title="Sales Report", columns=_doc_cols("Customer"),
                rows=_doc_rows(docs, "sale_date", lambda s: s.customer.name if s.customer else "Walk-in customer"),
                summary=_doc_summary(docs, "invoices"))


def purchases_report(db, biz, start, end):
    docs = _purchases(db, biz, start, end)
    return dict(title="Purchase Report", columns=_doc_cols("Supplier"),
                rows=_doc_rows(docs, "order_date", lambda p: p.supplier.name if p.supplier else ""),
                summary=_doc_summary(docs, "purchase orders"))


def inventory_report(db, biz, start, end):
    q = db.query(InventoryTxn, Product).join(Product, Product.id == InventoryTxn.product_id).filter(
        InventoryTxn.business_id == biz.id)
    if start:
        q = q.filter(func.date(InventoryTxn.created_at) >= start)
    if end:
        q = q.filter(func.date(InventoryTxn.created_at) <= end)
    rows = [dict(date=t.created_at, product=p.name, sku=p.sku, kind=t.kind, quantity=t.quantity,
                 balance=t.balance_after, reason=t.reason or "") for t, p in q.order_by(InventoryTxn.created_at).all()]
    ins = sum((d(r["quantity"]) for r in rows if d(r["quantity"]) > 0), ZERO)
    outs = sum((-d(r["quantity"]) for r in rows if d(r["quantity"]) < 0), ZERO)
    return dict(title="Inventory Movement Report",
                columns=[C("date", "Date", "datetime"), C("product", "Product"), C("sku", "SKU"), C("kind", "Type"),
                         C("quantity", "Qty", "qty"), C("balance", "Balance", "qty"), C("reason", "Reason")],
                rows=rows, summary=[S("Movements", len(rows), "int"), S("Units in", ins, "qty"), S("Units out", outs, "qty")])


def profit_loss_report(db, biz, start, end):
    sales, purchases = _sales(db, biz, start, end), _purchases(db, biz, start, end)
    net_sales = sum((d(s.subtotal) - d(s.discount_total) for s in sales), ZERO)
    tax_collected = sum((d(s.tax_total) for s in sales), ZERO)
    net_purchases = sum((d(p.subtotal) - d(p.discount_total) for p in purchases), ZERO)
    tax_paid = sum((d(p.tax_total) for p in purchases), ZERO)
    q = db.query(func.coalesce(func.sum(SaleItem.quantity * SaleItem.cost_price), 0)).join(
        Sale, Sale.id == SaleItem.sale_id).filter(Sale.business_id == biz.id, Sale.status.in_(VALID))
    if start:
        q = q.filter(Sale.sale_date >= start)
    if end:
        q = q.filter(Sale.sale_date <= end)
    cogs = q2(q.scalar())
    gross = net_sales - cogs
    pq = db.query(Payment.kind, func.coalesce(func.sum(Payment.amount), 0)).filter(Payment.business_id == biz.id)
    if start:
        pq = pq.filter(Payment.paid_on >= start)
    if end:
        pq = pq.filter(Payment.paid_on <= end)
    cash = dict(pq.group_by(Payment.kind).all())
    rows = [dict(metric="Net sales (excl. tax)", amount=net_sales), dict(metric="Cost of goods sold", amount=cogs),
            dict(metric="Gross profit", amount=gross),
            dict(metric="Gross margin %", amount=q2(gross / net_sales * 100) if net_sales else ZERO),
            dict(metric="Net purchases (excl. tax)", amount=net_purchases),
            dict(metric="GST collected on sales", amount=tax_collected), dict(metric="GST paid on purchases", amount=tax_paid),
            dict(metric="Net GST payable", amount=tax_collected - tax_paid),
            dict(metric="Payments received (cash basis)", amount=q2(cash.get("sale", 0))),
            dict(metric="Payments made (cash basis)", amount=q2(cash.get("purchase", 0)))]
    return dict(title="Profit & Loss Summary", columns=[C("metric", "Metric"), C("amount", "Amount", "money")],
                rows=rows, summary=[S("Gross profit", gross)])


def stock_valuation_report(db, biz, start=None, end=None):
    prods = db.query(Product).filter(Product.business_id == biz.id, Product.deleted_at.is_(None)).order_by(Product.name).all()
    rows = [dict(product=p.name, sku=p.sku, unit=p.unit, stock=p.current_stock, cost=p.purchase_price,
                 value=q2(d(p.current_stock) * d(p.purchase_price)), price=p.selling_price,
                 retail=q2(d(p.current_stock) * d(p.selling_price))) for p in prods]
    return dict(title="Stock Valuation Report",
                columns=[C("product", "Product"), C("sku", "SKU"), C("unit", "Unit"), C("stock", "Stock", "qty"),
                         C("cost", "Cost price", "money"), C("value", "Stock value (cost)", "money"),
                         C("price", "Selling price", "money"), C("retail", "Stock value (retail)", "money")],
                rows=rows, summary=[S("Products", len(rows), "int"), S("Total stock value (cost)", sum((r["value"] for r in rows), ZERO)),
                                    S("Total stock value (retail)", sum((r["retail"] for r in rows), ZERO))])


def low_stock_report(db, biz, start=None, end=None):
    prods = db.query(Product).filter(Product.business_id == biz.id, Product.deleted_at.is_(None),
                                     Product.is_active.is_(True)).order_by(Product.name).all()
    rows = [dict(product=p.name, sku=p.sku, stock=p.current_stock, minimum=effective_min(p, biz),
                 status="Out of stock" if stock_status(p, biz) == "out" else "Low stock",
                 reorder=max(effective_min(p, biz) * 2 - d(p.current_stock), ZERO))
            for p in prods if stock_status(p, biz) != "ok"]
    return dict(title="Low Stock Report",
                columns=[C("product", "Product"), C("sku", "SKU"), C("stock", "Stock", "qty"), C("minimum", "Minimum", "qty"),
                         C("status", "Status"), C("reorder", "Suggested reorder qty", "qty")],
                rows=rows, summary=[S("Items needing attention", len(rows), "int")])


def _party_report(title, docs, party_attr, label):
    agg = {}
    for x in docs:
        p = getattr(x, party_attr)
        name = p.name if p else "Walk-in customer"
        a = agg.setdefault(name, dict(party=name, count=0, total=ZERO, paid=ZERO))
        a["count"] += 1
        a["total"] += d(x.total)
        a["paid"] += d(x.paid_amount)
    rows = sorted(({**a, "balance": a["total"] - a["paid"]} for a in agg.values()), key=lambda r: -r["total"])
    return dict(title=title, columns=[C("party", label), C("count", "Documents", "int"), C("total", "Total", "money"),
                                      C("paid", "Paid", "money"), C("balance", "Outstanding", "money")],
                rows=rows, summary=[S(f"{label}s", len(rows), "int"), S("Total", sum((r["total"] for r in rows), ZERO)),
                                    S("Outstanding", sum((r["balance"] for r in rows), ZERO))])


def suppliers_report(db, biz, start, end):
    return _party_report("Supplier Report", _purchases(db, biz, start, end), "supplier", "Supplier")


def customers_report(db, biz, start, end):
    return _party_report("Customer Report", _sales(db, biz, start, end), "customer", "Customer")


def payments_report(db, biz, start, end):
    q = db.query(Payment).filter(Payment.business_id == biz.id)
    if start:
        q = q.filter(Payment.paid_on >= start)
    if end:
        q = q.filter(Payment.paid_on <= end)
    rows, rec, paid = [], ZERO, ZERO
    for p in q.order_by(Payment.paid_on, Payment.created_at).all():
        doc = p.sale if p.kind == "sale" else p.purchase
        party = ((doc.customer.name if doc.customer else "Walk-in customer") if p.kind == "sale" else doc.supplier.name)
        rows.append(dict(date=p.paid_on, direction="Received" if p.kind == "sale" else "Paid", number=doc.number,
                         party=party, method=p.method, reference=p.reference or "", amount=p.amount))
        if p.kind == "sale":
            rec += d(p.amount)
        else:
            paid += d(p.amount)
    return dict(title="Payment Report",
                columns=[C("date", "Date", "date"), C("direction", "Direction"), C("number", "Document"), C("party", "Party"),
                         C("method", "Method"), C("reference", "Reference"), C("amount", "Amount", "money")],
                rows=rows, summary=[S("Received", rec), S("Paid", paid), S("Net", rec - paid)])


BUILDERS = dict(sales=sales_report, purchases=purchases_report, inventory=inventory_report,
                profit_loss=profit_loss_report, stock_valuation=stock_valuation_report, low_stock=low_stock_report,
                suppliers=suppliers_report, customers=customers_report, payments=payments_report)


def build_report(db, biz, kind, start, end):
    if kind not in BUILDERS:
        raise ApiError(404, "unknown_report", f"Unknown report '{kind}'.")
    rep = BUILDERS[kind](db, biz, start, end)
    rep.update(kind=kind, start=start, end=end)
    return rep
