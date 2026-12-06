import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..common import ApiError, ser
from ..database import get_db
from ..deps import Ctx, get_ctx, need
from ..models import Payment
from ..schemas import PaymentIn
from ..services import payments as svc

router = APIRouter(prefix="/api/payments", tags=["payments"])


@router.get("")
def list_payments(kind: Optional[str] = Query(None, pattern="^(sale|purchase)$"), start: Optional[date] = None,
                  end: Optional[date] = None, limit: int = Query(25, ge=1, le=200), offset: int = Query(0, ge=0),
                  ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    base = db.query(Payment).filter(Payment.business_id == ctx.business_id)
    if kind:
        base = base.filter(Payment.kind == kind)
    if start:
        base = base.filter(Payment.paid_on >= start)
    if end:
        base = base.filter(Payment.paid_on <= end)
    rows = base.order_by(Payment.paid_on.desc(), Payment.created_at.desc()).limit(limit).offset(offset).all()
    return dict(items=[svc.payment_out(p) for p in rows], total=base.count())


@router.post("", status_code=201)
def create(data: PaymentIn, ctx: Ctx = Depends(need("payments.write")), db: Session = Depends(get_db)):
    p = svc.record_payment(db, ctx, data.kind, data.doc_id, data.amount, data.method, data.reference, data.paid_on, data.notes)
    db.commit()
    return svc.payment_out(p)


@router.delete("/{pid}")
def delete(pid: uuid.UUID, ctx: Ctx = Depends(need("admin")), db: Session = Depends(get_db)):
    p = db.query(Payment).filter(Payment.id == pid, Payment.business_id == ctx.business_id).first()
    if not p:
        raise ApiError(404, "payment_not_found", "Payment not found.")
    svc.delete_payment(db, ctx, p)
    db.commit()
    return {"ok": True}
