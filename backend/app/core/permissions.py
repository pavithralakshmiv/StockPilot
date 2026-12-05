from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import verify_token
from app.database.connection import get_db
from app.models import Business, BusinessMember


@dataclass
class Ctx:
    user_id: str
    business: Business
    role: str
    db: Session


def get_ctx(user_id: str = Depends(verify_token), x_business_id: int = Header(...),
            db: Session = Depends(get_db)) -> Ctx:
    """The business id from the client is never trusted: membership is checked on every request."""
    m = db.scalar(select(BusinessMember).where(
        BusinessMember.business_id == x_business_id, BusinessMember.user_id == user_id,
        BusinessMember.is_active.is_(True)))
    if not m:
        raise HTTPException(403, "Not a member of this business")
    return Ctx(user_id, db.get(Business, x_business_id), m.role, db)


def require_admin(ctx: Ctx = Depends(get_ctx)) -> Ctx:
    if ctx.role != "admin":
        raise HTTPException(403, "Admin role required")
    return ctx
