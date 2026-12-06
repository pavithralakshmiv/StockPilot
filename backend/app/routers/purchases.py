import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..common import ApiError
from ..database import get_db
from ..deps import Ctx, get_ctx, need
from ..models import Payment, Purchase, Supplier
from ..schemas import PurchaseIn, ReceiveIn
from ..services import documents, purchases as svc

router = APIRouter(prefix="/api/purchases", tags=["purchases"])


def _detail(db, ctx, po):
    pays = db.query(Payment).filter(Payment.purchase_id == po.id, Payment.business_id == ctx.business_id).order_by(Payment.paid_on, Payment.created_at).all()
    return svc.purchase_out(po, True, pays)


@router.get("")
def list_purchases(q: Optional[str] = None, status: Optional[str] = None, supplier_id: Optional[uuid.UUID] = None,
                   start: Optional[date] = None, end: Optional[date] = None,
                   limit: int = Query(25, ge=1, le=200), offset: int = Query(0, ge=0),
                   ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    base = db.query(Purchase).join(Supplier, Supplier.id == Purchase.supplier_id).filter(Purchase.business_id == ctx.business_id)
    if q:
        like = f"%{q.lower()}%"
        from sqlalchemy import func
        base = base.filter(or_(func.lower(Purchase.number).like(like), func.lower(Supplier.name).like(like)))
    if status:
        base = base.filter(Purchase.status == status)
    if supplier_id:
        base = base.filter(Purchase.supplier_id == supplier_id)
    if start:
        base = base.filter(Purchase.order_date >= start)
    if end:
        base = base.filter(Purchase.order_date <= end)
    rows = base.order_by(Purchase.order_date.desc(), Purchase.created_at.desc()).limit(limit).offset(offset).all()
    return dict(items=[svc.purchase_out(p) for p in rows], total=base.count())


@router.post("", status_code=201)
def create(data: PurchaseIn, ctx: Ctx = Depends(need("purchases.write")), db: Session = Depends(get_db)):
    po = svc.create_purchase(db, ctx, data)
    db.commit()
    return _detail(db, ctx, po)


@router.get("/{pid}")
def get(pid: uuid.UUID, ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    return _detail(db, ctx, svc.get_purchase(db, ctx, pid))


@router.put("/{pid}")
def update(pid: uuid.UUID, data: PurchaseIn, ctx: Ctx = Depends(need("purchases.write")), db: Session = Depends(get_db)):
    po = svc.get_purchase(db, ctx, pid, lock=True)
    svc.update_purchase(db, ctx, po, data)
    db.commit()
    return _detail(db, ctx, po)


@router.post("/{pid}/submit")
def submit(pid: uuid.UUID, ctx: Ctx = Depends(need("purchases.write")), db: Session = Depends(get_db)):
    po = svc.get_purchase(db, ctx, pid, lock=True)
    svc.submit_purchase(db, ctx, po)
    db.commit()
    return _detail(db, ctx, po)


@router.post("/{pid}/receive")
def receive(pid: uuid.UUID, data: ReceiveIn, ctx: Ctx = Depends(need("purchases.receive")), db: Session = Depends(get_db)):
    po = svc.get_purchase(db, ctx, pid, lock=True)  # row lock: two concurrent receives cannot both pass
    svc.receive_purchase(db, ctx, po, data)
    db.commit()
    return _detail(db, ctx, po)


@router.post("/{pid}/cancel")
def cancel(pid: uuid.UUID, ctx: Ctx = Depends(need("admin")), db: Session = Depends(get_db)):
    po = svc.get_purchase(db, ctx, pid, lock=True)
    svc.cancel_purchase(db, ctx, po)
    db.commit()
    return _detail(db, ctx, po)


@router.get("/{pid}/pdf")
def pdf(pid: uuid.UUID, ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    po = svc.get_purchase(db, ctx, pid)
    return Response(documents.purchase_pdf(ctx.business, po), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{po.number}.pdf"'})
