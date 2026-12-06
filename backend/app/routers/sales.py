import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import Ctx, get_ctx, need
from ..models import Customer, Payment, Sale
from ..schemas import SaleIn
from ..services import documents, payments as pay_svc, sales as svc

router = APIRouter(prefix="/api/sales", tags=["sales"])


def _payments(db, ctx, sale):
    return db.query(Payment).filter(Payment.sale_id == sale.id, Payment.business_id == ctx.business_id).order_by(Payment.paid_on, Payment.created_at).all()


@router.get("")
def list_sales(q: Optional[str] = None, status: Optional[str] = None, customer_id: Optional[uuid.UUID] = None,
               start: Optional[date] = None, end: Optional[date] = None,
               limit: int = Query(25, ge=1, le=200), offset: int = Query(0, ge=0),
               ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    base = db.query(Sale).outerjoin(Customer, Customer.id == Sale.customer_id).filter(Sale.business_id == ctx.business_id)
    if q:
        like = f"%{q.lower()}%"
        base = base.filter(or_(func.lower(Sale.number).like(like), func.lower(Customer.name).like(like)))
    if status:
        base = base.filter(Sale.status == status)
    if customer_id:
        base = base.filter(Sale.customer_id == customer_id)
    if start:
        base = base.filter(Sale.sale_date >= start)
    if end:
        base = base.filter(Sale.sale_date <= end)
    rows = base.order_by(Sale.sale_date.desc(), Sale.created_at.desc()).limit(limit).offset(offset).all()
    return dict(items=[svc.sale_out(s) for s in rows], total=base.count())


@router.post("", status_code=201)
def create(data: SaleIn, ctx: Ctx = Depends(need("sales.write")), db: Session = Depends(get_db)):
    sale = svc.create_sale(db, ctx, data)
    if data.payment:
        if data.status != "Completed":
            from ..common import ApiError
            raise ApiError(422, "payment_on_draft", "Complete the sale before recording a payment.")
        pay_svc.record_payment(db, ctx, "sale", sale.id, data.payment.amount, data.payment.method, data.payment.reference, sale.sale_date)
    db.commit()  # invoice + stock deduction + payment: one transaction
    return svc.sale_out(sale, True, _payments(db, ctx, sale))


@router.get("/{sid}")
def get(sid: uuid.UUID, ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    s = svc.get_sale(db, ctx, sid)
    return svc.sale_out(s, True, _payments(db, ctx, s))


@router.put("/{sid}")
def update(sid: uuid.UUID, data: SaleIn, ctx: Ctx = Depends(need("sales.write")), db: Session = Depends(get_db)):
    s = svc.get_sale(db, ctx, sid, lock=True)
    svc.update_sale(db, ctx, s, data)
    db.commit()
    return svc.sale_out(s, True, _payments(db, ctx, s))


@router.post("/{sid}/complete")
def complete(sid: uuid.UUID, ctx: Ctx = Depends(need("sales.write")), db: Session = Depends(get_db)):
    s = svc.get_sale(db, ctx, sid, lock=True)
    svc.complete_sale(db, ctx, s)
    db.commit()
    return svc.sale_out(s, True, _payments(db, ctx, s))


@router.post("/{sid}/cancel")
def cancel(sid: uuid.UUID, ctx: Ctx = Depends(need("admin")), db: Session = Depends(get_db)):
    s = svc.get_sale(db, ctx, sid, lock=True)
    svc.cancel_sale(db, ctx, s)
    db.commit()
    return svc.sale_out(s, True, _payments(db, ctx, s))


@router.get("/{sid}/pdf")
def pdf(sid: uuid.UUID, ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    s = svc.get_sale(db, ctx, sid)
    return Response(documents.invoice_pdf(ctx.business, s, _payments(db, ctx, s)), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{s.number}.pdf"'})
