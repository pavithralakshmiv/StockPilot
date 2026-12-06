"""Shared helpers: errors, money maths, serialisation, audit + notifications."""
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from .config import get_settings
from .models import AuditLog, Notification

ZERO = Decimal("0")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


def d(v) -> Decimal:
    if isinstance(v, Decimal):
        return v
    return Decimal(str(v if v is not None else 0))


def q2(v) -> Decimal:
    return d(v).quantize(Decimal("0.01"), ROUND_HALF_UP)


def q3(v) -> Decimal:
    return d(v).quantize(Decimal("0.001"), ROUND_HALF_UP)


def utcnow():
    return datetime.now(timezone.utc)


def today_local() -> date:
    off = timedelta(minutes=get_settings().tz_offset_minutes)
    return (datetime.now(timezone.utc) + off).date()


def ser(obj, **extra) -> dict:
    """Plain dict of a model's columns (+extras). FastAPI encodes Decimal as number."""
    out = {c.key: getattr(obj, c.key) for c in obj.__table__.columns}
    out.update(extra)
    return out


def pay_status(doc) -> str:
    if d(doc.paid_amount) <= 0:
        return "Unpaid"
    return "Paid" if d(doc.paid_amount) >= d(doc.total) else "Partial"


def calc_lines(lines, default_tax):
    """lines: dicts with qty, unit_price, discount (amount), tax_rate (None -> default).
    Returns (computed_lines, totals). All Decimal, 2dp, half-up."""
    out, sub, disc, tax, tot = [], ZERO, ZERO, ZERO, ZERO
    for ln in lines:
        gross = q2(d(ln["qty"]) * d(ln["unit_price"]))
        dis = q2(ln.get("discount") or 0)
        if dis > gross:
            raise ApiError(422, "invalid_discount", "Discount cannot be more than the line amount.")
        rate = d(ln["tax_rate"] if ln.get("tax_rate") is not None else default_tax)
        taxable = gross - dis
        tv = q2(taxable * rate / 100)
        lt = taxable + tv
        out.append({**ln, "tax_rate": rate, "line_total": lt})
        sub += gross
        disc += dis
        tax += tv
        tot += lt
    return out, {"subtotal": sub, "discount_total": disc, "tax_total": tax, "total": tot}


def audit(db, ctx, action, entity, entity_id=None, detail=None):
    db.add(AuditLog(business_id=ctx.business_id, user_id=ctx.user.id, action=action, entity=entity,
                    entity_id=str(entity_id) if entity_id else None, detail=detail))


def notify(db, business_id, type_, title, message=None, ref_type=None, ref_id=None, dedupe_key=None):
    if dedupe_key:
        exists = db.query(Notification.id).filter(Notification.business_id == business_id,
                                                  Notification.dedupe_key == dedupe_key,
                                                  Notification.is_read.is_(False)).first()
        if exists:
            return None
    n = Notification(business_id=business_id, type=type_, title=title, message=message, ref_type=ref_type,
                     ref_id=ref_id, dedupe_key=dedupe_key)
    db.add(n)
    return n


def range_from(kind: str | None, start: date | None, end: date | None):
    """today | 7d | 30d | month | custom -> (start, end) inclusive."""
    t = today_local()
    if kind == "today":
        return t, t
    if kind == "7d":
        return t - timedelta(days=6), t
    if kind == "30d":
        return t - timedelta(days=29), t
    if kind == "month":
        return t.replace(day=1), t
    if kind == "custom":
        if not start or not end:
            raise ApiError(422, "invalid_range", "Custom range needs start and end dates.")
        if start > end:
            raise ApiError(422, "invalid_range", "Start date must be on or before end date.")
        return start, end
    return start, end  # no range -> whatever was passed (may be None)
