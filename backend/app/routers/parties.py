"""Suppliers and customers share one implementation."""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..common import ApiError, audit, d, pay_status, ser, utcnow
from ..database import get_db
from ..deps import Ctx, get_ctx, need
from ..models import Customer, Payment, Purchase, Sale, Supplier
from ..schemas import PartyIn


def make_router(Model, DocModel, fk_col, path, label, perm, doc_date_col):
    router = APIRouter(prefix=f"/api/{path}", tags=[path])

    def totals(db, ctx, ids=None):
        q = db.query(fk_col, func.count(DocModel.id), func.coalesce(func.sum(DocModel.total), 0),
                     func.coalesce(func.sum(DocModel.total - DocModel.paid_amount), 0)).filter(
            DocModel.business_id == ctx.business_id, DocModel.status.notin_(["Draft", "Cancelled"]), fk_col.isnot(None))
        if ids is not None:
            q = q.filter(fk_col.in_(ids))
        return {pid: dict(doc_count=c, total_billed=d(t), outstanding=d(o)) for pid, c, t, o in q.group_by(fk_col).all()}

    def out(p, t):
        return ser(p, **t.get(p.id, dict(doc_count=0, total_billed=0, outstanding=0)))

    def get(db, ctx, pid):
        p = db.query(Model).filter(Model.id == pid, Model.business_id == ctx.business_id, Model.deleted_at.is_(None)).first()
        if not p:
            raise ApiError(404, f"{path[:-1]}_not_found", f"{label} not found.")
        return p

    @router.get("")
    def list_(q: Optional[str] = None, limit: int = Query(25, ge=1, le=500), offset: int = Query(0, ge=0),
              ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
        f = [Model.business_id == ctx.business_id, Model.deleted_at.is_(None)]
        if q:
            like = f"%{q.lower()}%"
            f.append(or_(func.lower(Model.name).like(like), func.lower(Model.phone).like(like),
                         func.lower(Model.email).like(like), func.lower(Model.contact_person).like(like),
                         func.lower(Model.gstin).like(like)))
        base = db.query(Model).filter(*f)
        rows = base.order_by(Model.name).limit(limit).offset(offset).all()
        t = totals(db, ctx, [r.id for r in rows])
        return dict(items=[out(r, t) for r in rows], total=base.count())

    @router.post("", status_code=201)
    def create(data: PartyIn, ctx: Ctx = Depends(need(perm)), db: Session = Depends(get_db)):
        p = Model(business_id=ctx.business_id, **data.model_dump())
        db.add(p)
        db.flush()
        audit(db, ctx, "create", path[:-1], p.id)
        db.commit()
        return out(p, {})

    @router.get("/{pid}")
    def detail(pid: uuid.UUID, ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
        p = get(db, ctx, pid)
        t = totals(db, ctx, [pid])
        docs = db.query(DocModel).filter(DocModel.business_id == ctx.business_id, fk_col == pid).order_by(
            doc_date_col.desc(), DocModel.created_at.desc()).limit(100).all()
        history = [dict(id=x.id, number=x.number, date=getattr(x, doc_date_col.key), status=x.status, total=x.total,
                        paid=x.paid_amount, outstanding=d(x.total) - d(x.paid_amount), payment_status=pay_status(x)) for x in docs]
        return dict(**out(p, t), history=history)

    @router.put("/{pid}")
    def update(pid: uuid.UUID, data: PartyIn, ctx: Ctx = Depends(need(perm)), db: Session = Depends(get_db)):
        p = get(db, ctx, pid)
        for k, v in data.model_dump().items():
            setattr(p, k, v)
        audit(db, ctx, "update", path[:-1], p.id)
        db.commit()
        return out(p, totals(db, ctx, [pid]))

    @router.delete("/{pid}")
    def delete(pid: uuid.UUID, ctx: Ctx = Depends(need("admin")), db: Session = Depends(get_db)):
        p = get(db, ctx, pid)
        if totals(db, ctx, [pid]).get(pid, {}).get("outstanding", 0) > 0:
            raise ApiError(409, "has_outstanding", f"{label} has an outstanding balance. Settle it before deleting.")
        p.deleted_at = utcnow()  # soft delete keeps invoice history intact
        audit(db, ctx, "delete", path[:-1], p.id)
        db.commit()
        return {"ok": True}

    return router


suppliers = make_router(Supplier, Purchase, Purchase.supplier_id, "suppliers", "Supplier", "suppliers.write", Purchase.order_date)
customers = make_router(Customer, Sale, Sale.customer_id, "customers", "Customer", "customers.write", Sale.sale_date)
