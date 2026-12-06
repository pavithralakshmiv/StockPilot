from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..common import ApiError, audit, ser
from ..database import get_db
from ..deps import ALL_PERMS, STAFF_DEFAULT, Ctx, need
from ..models import Invite, Member
from ..schemas import InviteIn, MemberUpdate

router = APIRouter(prefix="/api/staff", tags=["staff"])


def _check_perms(perms):
    if perms is None:
        return None
    bad = [p for p in perms if p not in ALL_PERMS]
    if bad:
        raise ApiError(422, "bad_permission", f"Unknown permission: {bad[0]}")
    return perms


@router.get("")
def list_staff(ctx: Ctx = Depends(need("admin")), db: Session = Depends(get_db)):
    members = db.query(Member).filter(Member.business_id == ctx.business_id).order_by(Member.created_at).all()
    invites = db.query(Invite).filter(Invite.business_id == ctx.business_id, Invite.status == "pending").all()
    return dict(members=[ser(m, permissions=ALL_PERMS if m.role == "admin" else (m.permissions if m.permissions is not None else STAFF_DEFAULT),
                             is_self=m.user_id == ctx.user.id) for m in members],
                invites=[ser(i) for i in invites], available_permissions=ALL_PERMS)


@router.post("/invites", status_code=201)
def invite(data: InviteIn, ctx: Ctx = Depends(need("admin")), db: Session = Depends(get_db)):
    if db.query(Member).filter(Member.business_id == ctx.business_id, Member.email == data.email, Member.is_active.is_(True)).first():
        raise ApiError(409, "already_member", "This person is already a member of your business.")
    inv = db.query(Invite).filter(Invite.business_id == ctx.business_id, Invite.email == data.email).first()
    perms = _check_perms(data.permissions)
    if inv:
        inv.role, inv.permissions, inv.status, inv.invited_by = data.role, perms, "pending", ctx.user.id
    else:
        inv = Invite(business_id=ctx.business_id, email=data.email, role=data.role, permissions=perms, invited_by=ctx.user.id)
        db.add(inv)
    audit(db, ctx, "invite", "staff", None, {"email": data.email, "role": data.role})
    db.commit()
    return ser(inv, note="Ask them to sign up / sign in with this exact email; the invitation will appear for them to accept.")


@router.delete("/invites/{invite_id}")
def revoke_invite(invite_id: UUID, ctx: Ctx = Depends(need("admin")), db: Session = Depends(get_db)):
    inv = db.query(Invite).filter(Invite.id == invite_id, Invite.business_id == ctx.business_id).first()
    if not inv:
        raise ApiError(404, "invite_not_found", "Invitation not found.")
    inv.status = "revoked"
    db.commit()
    return {"ok": True}


@router.put("/{member_id}")
def update_member(member_id: UUID, data: MemberUpdate, ctx: Ctx = Depends(need("admin")), db: Session = Depends(get_db)):
    m = db.query(Member).filter(Member.id == member_id, Member.business_id == ctx.business_id).first()
    if not m:
        raise ApiError(404, "member_not_found", "Staff member not found.")
    new_role = data.role or m.role
    new_active = m.is_active if data.is_active is None else data.is_active
    if m.role == "admin" and (new_role != "admin" or not new_active):
        others = db.query(Member).filter(Member.business_id == ctx.business_id, Member.role == "admin",
                                         Member.is_active.is_(True), Member.id != m.id).count()
        if others == 0:
            raise ApiError(409, "last_admin", "A business must keep at least one active admin.")
    m.role, m.is_active = new_role, new_active
    if data.permissions is not None:
        m.permissions = _check_perms(data.permissions)
    audit(db, ctx, "update", "staff", m.id, data.model_dump(exclude_unset=True))
    db.commit()
    return ser(m)
