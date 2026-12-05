# StockPilot — Smart Inventory. Better Business.

inventory SaaS for small Indian businesses. FastAPI + SQLAlchemy + Supabase Postgres/Auth; React frontend.

## Run the backend
    cd backend
    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env             # DATABASE_URL (Supabase Postgres) and SUPABASE_JWT_SECRET
    python -m app.database.init_db   # dev table creation (swap for Alembic migrations)
    uvicorn app.main:app --reload    # Swagger UI: http://localhost:8000/docs
    pytest                           # in-memory SQLite, no Supabase needed

## Run the frontend
    cd frontend && cp .env.example .env && npm install && npm run dev

## Where the rules live (all Python)
- Auth: Supabase JWT verified in core/security.py; X-Business-Id checked against business_members on every request (core/permissions.py). Admin-only actions use require_admin.
- Stock: every change goes through services/inventory.apply_movement (row-locked, records before/after, blocks negatives unless allow_negative_stock).
- Sales: one DB transaction covers stock, sale, payment and audit log; idempotency_key stops double submits.
- Purchases: stock rises only when goods are received, never above the ordered quantity.
- Dashboard: revenue (ex-tax), COGS (cost snapshot per sale line) and gross profit are separate figures.

## Not built yet
Screens for sales, purchases, suppliers, customers, notifications, reports, settings (APIs exist for the first five), report exports (CSV/Excel/PDF), staff invites, invoices table/print, Alembic migrations, Supabase RLS policies, image upload, categories table, stock transfer, refunds.
