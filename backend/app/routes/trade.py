from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from app.core.permissions import Ctx, get_ctx, require_admin
from app.models import Customer, PurchaseOrder, Sale, Supplier
from app.schemas import PartyIn, PaymentIn, PurchaseIn, PurchaseOut, ReceiveIn, SaleIn, SaleOut
from app.services import purchases, sales
from app.services.common import get_owned

router = APIRouter()


def party_routes(path: str, model, fields: set[str]):
    @router.get(f"/{path}", name=f"list_{path}")
    def list_(q: str | None = None, ctx: Ctx = Depends(get_ctx)):
        stmt = select(model).where(model.business_id == ctx.business.id)
        if q:
            stmt = stmt.where(model.name.ilike(f"%{q}%"))
        return ctx.db.scalars(stmt.order_by(model.name)).all()

    @router.post(f"/{path}", status_code=201, name=f"create_{path}")
    def create(data: PartyIn, ctx: Ctx = Depends(get_ctx)):
        obj = model(business_id=ctx.business.id, **data.model_dump(include=fields))
        ctx.db.add(obj)
        ctx.db.commit()
        return obj

    @router.put(f"/{path}/{{oid}}", name=f"update_{path}")
    def update(oid: int, data: PartyIn, ctx: Ctx = Depends(get_ctx)):
        obj = get_owned(ctx.db, model, ctx.business.id, oid)
        for k, v in data.model_dump(include=fields).items():
            setattr(obj, k, v)
        ctx.db.commit()
        return obj

    @router.delete(f"/{path}/{{oid}}", status_code=204, name=f"delete_{path}")
    def delete(oid: int, ctx: Ctx = Depends(require_admin)):
        ctx.db.delete(get_owned(ctx.db, model, ctx.business.id, oid))
        ctx.db.commit()


party_routes("suppliers", Supplier, {"name", "contact_person", "phone", "email", "address", "gstin", "notes"})
party_routes("customers", Customer, {"name", "phone", "email", "address", "gstin", "notes"})


@router.post("/sales", response_model=SaleOut, status_code=201)
def new_sale(data: SaleIn, ctx: Ctx = Depends(get_ctx)):
    return sales.create_sale(ctx.db, ctx.business, ctx.user_id, data)


@router.get("/sales", response_model=list[SaleOut])
def list_sales(limit: int = Query(50, le=200), ctx: Ctx = Depends(get_ctx)):
    return ctx.db.scalars(select(Sale).where(Sale.business_id == ctx.business.id)
                          .order_by(Sale.id.desc()).limit(limit)).all()


@router.get("/sales/{sid}", response_model=SaleOut)
def get_sale(sid: int, ctx: Ctx = Depends(get_ctx)):
    return get_owned(ctx.db, Sale, ctx.business.id, sid)


@router.post("/sales/{sid}/payments", response_model=SaleOut)
def pay_sale(sid: int, data: PaymentIn, ctx: Ctx = Depends(get_ctx)):
    return sales.record_payment(ctx.db, ctx.business, ctx.user_id, sid, data.amount, data.method)


@router.post("/purchases", response_model=PurchaseOut, status_code=201)
def new_purchase(data: PurchaseIn, ctx: Ctx = Depends(get_ctx)):
    return purchases.create_purchase(ctx.db, ctx.business, ctx.user_id, data)


@router.get("/purchases", response_model=list[PurchaseOut])
def list_purchases(ctx: Ctx = Depends(get_ctx)):
    return ctx.db.scalars(select(PurchaseOrder).where(PurchaseOrder.business_id == ctx.business.id)
                          .order_by(PurchaseOrder.id.desc()).limit(100)).all()


@router.post("/purchases/{pid}/receive", response_model=PurchaseOut)
def receive_purchase(pid: int, data: ReceiveIn, ctx: Ctx = Depends(get_ctx)):
    return purchases.receive(ctx.db, ctx.business, ctx.user_id, pid, data)
