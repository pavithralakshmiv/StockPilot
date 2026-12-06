import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..common import ApiError, d, notify, ser, today_local
from ..database import get_db
from ..deps import Ctx, get_ctx
from ..models import Notification, Purchase, Sale

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def sync_reminders(db, ctx):
    """Create one unread payment reminder per overdue document (dedupe key prevents repeats)."""
    t = today_local()
    for model, kind, party in ((Sale, "sale", lambda x: x.customer.name if x.customer else "Walk-in customer"),
                               (Purchase, "purchase", lambda x: x.supplier.name if x.supplier else "")):
        rows = db.query(model).filter(model.business_id == ctx.business_id, model.due_date.isnot(None), model.due_date <= t,
                                      model.status.notin_(["Draft", "Cancelled"]), model.total > model.paid_amount).limit(50).all()
        for x in rows:
            what = "Collect from" if kind == "sale" else "Pay"
            notify(db, ctx.business_id, "payment_reminder", f"Payment overdue: {x.number}",
                   f"{what} {party}: ₹{d(x.total) - d(x.paid_amount)} was due {x.due_date}.", kind, x.id, f"due:{kind}:{x.id}")
    db.commit()


@router.get("")
def list_(unread_only: bool = False, limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0),
          ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    sync_reminders(db, ctx)
    base = db.query(Notification).filter(Notification.business_id == ctx.business_id)
    if unread_only:
        base = base.filter(Notification.is_read.is_(False))
    rows = base.order_by(Notification.created_at.desc()).limit(limit).offset(offset).all()
    return dict(items=[ser(n) for n in rows], total=base.count())


@router.get("/count")
def count(ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    sync_reminders(db, ctx)
    n = db.query(func.count(Notification.id)).filter(Notification.business_id == ctx.business_id, Notification.is_read.is_(False)).scalar()
    return dict(unread=n)


@router.post("/read-all")
def read_all(ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.business_id == ctx.business_id, Notification.is_read.is_(False)).update({"is_read": True})
    db.commit()
    return {"ok": True}


@router.post("/{nid}/read")
def read(nid: uuid.UUID, ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == nid, Notification.business_id == ctx.business_id).first()
    if not n:
        raise ApiError(404, "notification_not_found", "Notification not found.")
    n.is_read = True
    db.commit()
    return ser(n)
