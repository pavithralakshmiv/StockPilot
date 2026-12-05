from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.models import Business, Payment, Product, Sale, SaleItem
from app.schemas import SaleIn
from app.services.common import audit, check_refs, get_owned, money
from app.services.inventory import apply_movement


def payment_status(total: Decimal, paid: Decimal) -> str:
    if paid <= 0 and total > 0:
        return "UNPAID"
    return "PAID" if paid >= total else "PARTIAL"


def create_sale(db: Session, business: Business, user_id: str, data: SaleIn) -> Sale:
    if data.idempotency_key:  # duplicate-submit protection
        existing = db.scalar(select(Sale).where(Sale.business_id == business.id,
                                                Sale.idempotency_key == data.idempotency_key))
        if existing:
            return existing
    try:
        check_refs(db, business.id, customer_id=data.customer_id)
        n = db.scalar(select(func.count()).select_from(Sale).where(Sale.business_id == business.id)) or 0
        sale = Sale(business_id=business.id, customer_id=data.customer_id, invoice_no=f"SI-{n + 1:05d}",
                    idempotency_key=data.idempotency_key, created_by=user_id)
        db.add(sale)
        subtotal = discount = tax = Decimal(0)
        for it in sorted(data.items, key=lambda i: i.product_id):  # stable lock order avoids deadlocks
            p: Product = get_owned(db, Product, business.id, it.product_id, lock=True)
            price = it.unit_price if it.unit_price is not None else p.selling_price
            gross, d = money(price * it.quantity), money(it.discount)
            if d > gross:
                raise DomainError(422, f"Discount exceeds line amount for '{p.name}'")
            t = money((gross - d) * it.tax_rate / 100)
            apply_movement(db, business, p, "OUT", it.quantity, user_id, "Sale", sale.invoice_no)
            sale.items.append(SaleItem(product_id=p.id, quantity=it.quantity, unit_price=price,
                                       cost_price=p.purchase_price, discount=d, tax_rate=it.tax_rate,
                                       line_total=gross - d + t))
            subtotal, discount, tax = subtotal + gross, discount + d, tax + t
        sale.subtotal, sale.discount_total, sale.tax_total = subtotal, discount, tax
        sale.total = subtotal - discount + tax
        paid = money(data.paid_amount)
        if paid > sale.total:
            raise DomainError(422, "Payment exceeds invoice total")
        sale.paid_amount, sale.payment_status = paid, payment_status(sale.total, paid)
        if paid > 0:
            sale.payments.append(Payment(business_id=business.id, amount=paid, method=data.payment_method))
        db.flush()
        audit(db, business.id, user_id, "SALE_CREATED", "sale", sale.id, total=sale.total)
        db.commit()  # stock, sale, payment and audit commit atomically
        return sale
    except Exception:
        db.rollback()
        raise


def record_payment(db: Session, business: Business, user_id: str, sale_id: int, amount, method: str) -> Sale:
    sale = get_owned(db, Sale, business.id, sale_id, lock=True)
    amount = money(amount)
    if amount > sale.total - sale.paid_amount:
        raise DomainError(422, "Payment exceeds outstanding balance")
    sale.paid_amount += amount
    sale.payment_status = payment_status(sale.total, sale.paid_amount)
    db.add(Payment(business_id=business.id, sale_id=sale.id, amount=amount, method=method))
    audit(db, business.id, user_id, "PAYMENT", "sale", sale.id, amount=amount)
    db.commit()
    return sale
