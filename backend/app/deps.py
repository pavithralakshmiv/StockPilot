"""Request context: authenticated user, business membership, role + permissions."""
from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from .common import ApiError
from .database import get_db
from .models import Business, Member
from .security import decode_token

ALL_PERMS = ["products.write", "inventory.write", "suppliers.write", "customers.write", "purchases.write",
             "purchases.receive", "sales.write", "payments.write", "reports.view"]
STAFF_DEFAULT = ["products.write", "inventory.write", "suppliers.write", "customers.write", "purchases.receive",
                 "sales.write", "payments.write"]


@dataclass
class AuthUser:
    id: UUID
    email: str | None
    email_verified: bool
    claims: dict


@dataclass
class Ctx:
    user: AuthUser
    member: Member
    business: Business

    @property
    def business_id(self):
        return self.business.id

    @property
    def is_admin(self):
        return self.member.role == "admin"

    @property
    def permissions(self):
        if self.is_admin:
            return list(ALL_PERMS)
        return list(self.member.permissions if self.member.permissions is not None else STAFF_DEFAULT)

    def can(self, perm: str) -> bool:
        if perm == "admin":
            return self.is_admin
        return self.is_admin or perm in self.permissions


def get_user(request: Request) -> AuthUser:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer ") or len(header) < 12:
        raise ApiError(401, "not_authenticated", "Please sign in to continue.")
    claims = decode_token(header[7:].strip())
    try:
        uid = UUID(claims["sub"])
    except (KeyError, ValueError):
        raise ApiError(401, "token_invalid", "Invalid authentication token.")
    meta = claims.get("user_metadata") or {}
    return AuthUser(id=uid, email=(claims.get("email") or "").lower() or None,
                    email_verified=meta.get("email_verified") is not False, claims=claims)


def get_ctx(request: Request, user: AuthUser = Depends(get_user), db: Session = Depends(get_db)) -> Ctx:
    q = db.query(Member).filter(Member.user_id == user.id, Member.is_active.is_(True))
    bid = request.headers.get("x-business-id")
    if bid:
        try:
            q = q.filter(Member.business_id == UUID(bid))
        except ValueError:
            raise ApiError(400, "bad_business_id", "X-Business-ID header is not a valid id.")
    member = q.order_by(Member.created_at).first()
    if not member:
        raise ApiError(403, "no_business_access",
                       "You do not have access to this business. Create a business or ask an admin to invite you.")
    business = db.get(Business, member.business_id)
    return Ctx(user=user, member=member, business=business)


def need(perm: str):
    def dep(ctx: Ctx = Depends(get_ctx)) -> Ctx:
        if not ctx.can(perm):
            raise ApiError(403, "forbidden", "You do not have permission to do this.")
        return ctx

    return dep
