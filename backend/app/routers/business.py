from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..common import audit, ser
from ..database import get_db
from ..deps import Ctx, get_ctx, need
from ..schemas import BusinessUpdate

router = APIRouter(prefix="/api/business", tags=["business"])


@router.get("")
def get_business(ctx: Ctx = Depends(get_ctx)):
    return ser(ctx.business, role=ctx.member.role, permissions=ctx.permissions, full_name=ctx.member.full_name)


@router.put("")
def update_business(data: BusinessUpdate, ctx: Ctx = Depends(need("admin")), db: Session = Depends(get_db)):
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is None and k in ("name", "owner_name", "currency", "invoice_prefix", "po_prefix", "default_tax_rate", "low_stock_threshold", "date_format"):
            continue
        setattr(ctx.business, k, v)
    audit(db, ctx, "update", "business", ctx.business_id)
    db.commit()
    return ser(ctx.business)
