from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..common import ApiError, audit, ser
from ..database import get_db
from ..deps import AuthUser, Ctx, get_ctx, get_user, STAFF_DEFAULT, ALL_PERMS
from ..models import Business, Invite, Member
from ..schemas import BusinessIn, ProfileIn

router = APIRouter(prefix="/api", tags=["auth"])


def _membership(m, b):
    perms = ALL_PERMS if m.role == "admin" else (m.permissions if m.permissions is not None else STAFF_DEFAULT)
    return dict(business_id=b.id, business_name=b.name, role=m.role, permissions=perms, full_name=m.full_name)


@router.get("/me")
def me(user: AuthUser = Depends(get_user), db: Session = Depends(get_db)):
    rows = (db.query(Member, Business).join(Business, Business.id == Member.business_id)
            .filter(Member.user_id == user.id, Member.is_active.is_(True)).order_by(Member.created_at).all())
    invites = []
    if user.email and user.email_verified:
        invs = db.query(Invite, Business).join(Business, Business.id == Invite.business_id).filter(
            Invite.email == user.email, Invite.status == "pending").all()
        invites = [dict(id=i.id, business_name=b.name, role=i.role) for i, b in invs]
    return dict(user=dict(id=user.id, email=user.email), memberships=[_membership(m, b) for m, b in rows],
                pending_invites=invites)


@router.post("/business", status_code=201)
def create_business(data: BusinessIn, user: AuthUser = Depends(get_user), db: Session = Depends(get_db)):
    b = Business(**data.model_dump())
    db.add(b)
    db.flush()
    m = Member(business_id=b.id, user_id=user.id, email=user.email, full_name=data.owner_name, role="admin")
    db.add(m)
    db.commit()
    return _membership(m, b)


@router.post("/invites/{invite_id}/accept")
def accept_invite(invite_id: UUID, user: AuthUser = Depends(get_user), db: Session = Depends(get_db)):
    inv = db.get(Invite, invite_id)
    if not inv or inv.status != "pending" or not user.email or inv.email != user.email:
        raise ApiError(404, "invite_not_found", "Invitation not found or no longer valid.")
    if not user.email_verified:
        raise ApiError(403, "email_unverified", "Verify your email address before accepting invitations.")
    m = db.query(Member).filter(Member.business_id == inv.business_id, Member.user_id == user.id).first()
    if m:
        m.is_active, m.role, m.permissions = True, inv.role, inv.permissions
    else:
        m = Member(business_id=inv.business_id, user_id=user.id, email=user.email, role=inv.role, permissions=inv.permissions)
        db.add(m)
    inv.status = "accepted"
    db.commit()
    return _membership(m, db.get(Business, inv.business_id))


@router.put("/me/profile")
def update_profile(data: ProfileIn, ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    ctx.member.full_name = data.full_name
    db.commit()
    return dict(full_name=data.full_name)
