from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from ..common import ApiError, range_from
from ..database import get_db
from ..deps import Ctx, get_ctx, need
from ..services import documents
from ..services.dashboard import build_dashboard
from ..services.reports import REPORTS, build_report

router = APIRouter(prefix="/api", tags=["reports"])


@router.get("/dashboard")
def dashboard(days: int = Query(30, ge=7, le=365), ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_db)):
    return build_dashboard(db, ctx.business, days)


@router.get("/reports")
def report_types(ctx: Ctx = Depends(need("reports.view"))):
    return REPORTS


@router.get("/reports/{kind}")
def report(kind: str, range: str = Query("30d", pattern="^(today|7d|30d|month|custom|all)$"),
           start: Optional[date] = None, end: Optional[date] = None,
           format: str = Query("json", pattern="^(json|csv|xlsx|pdf)$"),
           ctx: Ctx = Depends(need("reports.view")), db: Session = Depends(get_db)):
    s, e = (None, None) if range == "all" else range_from(range, start, end)
    rep = build_report(db, ctx.business, kind, s, e)
    if format == "json":
        return rep
    name = f"{kind}-{s or 'all'}-{e or 'all'}"
    if format == "csv":
        return Response(documents.report_csv(rep), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})
    if format == "xlsx":
        return Response(documents.report_xlsx(rep), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="{name}.xlsx"'})
    return Response(documents.report_pdf(rep, ctx.business.name), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{name}.pdf"'})
