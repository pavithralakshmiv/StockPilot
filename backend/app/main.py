import logging
import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from .common import ApiError
from .config import get_settings
from .database import engine
from .models import Base
from .routers import auth, business, catalog, inventory, notifications, parties, payments, purchases, reports, sales, staff

log = logging.getLogger("stockpilot")
settings = get_settings()

app = FastAPI(title="StockPilot API", version="1.0.0", description="Smart Inventory. Better Business.")

@app.middleware("http")
async def catch_all(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception:  # noqa - logged, never swallowed silently
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Something went wrong on the server. Please try again.", "code": "server_error"})


app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                   allow_methods=["*"], allow_headers=["Authorization", "Content-Type", "X-Business-ID"],
                   expose_headers=["Content-Disposition"])


@app.exception_handler(ApiError)
async def api_error(_: Request, e: ApiError):
    return JSONResponse(status_code=e.status, content={"detail": e.message, "code": e.code})


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, e: RequestValidationError):
    msgs = []
    for err in e.errors():
        loc = ".".join(str(x) for x in err["loc"] if x not in ("body", "query", "path"))
        msgs.append(f"{loc}: {err['msg']}" if loc else err["msg"])
    return JSONResponse(status_code=422, content={"detail": "; ".join(msgs) or "Invalid request.", "code": "validation_error"})


@app.exception_handler(IntegrityError)
async def integrity_error(_: Request, e: IntegrityError):
    log.warning("integrity error: %s", e.orig)
    return JSONResponse(status_code=409, content={"detail": "That change conflicts with existing data (duplicate or in use).", "code": "conflict"})


@app.on_event("startup")
def startup():
    if settings.auto_create_tables:
        Base.metadata.create_all(engine)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def health_db():
    try:
        with engine.connect() as c:
            c.execute(text("select 1"))
        return {"status": "ok", "database": "connected"}
    except Exception as e:  # noqa
        log.error("db health failed: %s", type(e).__name__)
        return JSONResponse(status_code=503, content={"status": "error", "database": "unreachable"})


for r in (auth.router, business.router, staff.router, catalog.router, parties.suppliers, parties.customers,
          purchases.router, sales.router, payments.router, inventory.router, notifications.router, reports.router):
    app.include_router(r)

os.makedirs(settings.upload_dir, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")
