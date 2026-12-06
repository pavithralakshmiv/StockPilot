# StockPilot — Smart Inventory. Better Business.

Full-stack inventory SaaS for Indian SMBs: **FastAPI + SQLAlchemy + Alembic** backend, **React + Vite + Recharts + Lucide** frontend, **Supabase** (PostgreSQL + Auth + optional Storage).

> **Status — please read.** This codebase was written in a sandbox with no internet, so the backend test-suite
> (`backend/tests`), `npm install` and `npm run build` have **not been run yet**. Only syntax checks, and a smoke test of the
> PDF/Excel/CSV generators, were executed. Run the commands in *Verify* below first and fix anything they surface.

## 1. Prerequisites
Python 3.11+, Node 18+, a Supabase project.

## 2. Supabase setup
1. **Authentication → Providers → Email**: enabled. Keep **Confirm email** ON for production (staff invitations are matched by verified email).
   For quick local testing you may turn it off.
2. **Authentication → URL Configuration**: add `http://localhost:5173` as Site URL and `http://localhost:5173/reset-password` as a redirect URL.
3. Copy from **Project Settings**: Project URL, anon key (frontend), database connection string (backend; use the pooler URI with `?sslmode=require`).
   - Tokens signed with the legacy JWT secret → set `SUPABASE_JWT_SECRET`.
   - Projects on asymmetric signing keys → leave `SUPABASE_JWT_SECRET` empty; the backend verifies via `SUPABASE_URL/auth/v1/.well-known/jwks.json`.
4. Never put the `service_role` key in the frontend. It is only used (optionally) by the backend for image uploads.

## 3. Backend
```bash
cd backend
python -m venv .venv && .venv\Scripts\activate        # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env                                  # then fill in values (never commit .env)
alembic upgrade head                                    # creates missing tables only; never drops anything
# optional: run supabase/rls.sql in the Supabase SQL editor
uvicorn app.main:app --reload --port 8000
```
API: http://localhost:8000 · Swagger docs: http://localhost:8000/docs · health: `/health`, `/health/db`

## 4. Frontend
```bash
cd frontend
npm install
copy .env.example .env      # VITE_API_URL, VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY
npm run dev                 # http://localhost:5173
```

## 5. Verify
```bash
cd backend && pytest -q          # in-memory SQLite; covers auth, validation, purchases, receiving, sales, oversell, payments,
                                 # cancellations, dashboard, reports/exports, tenant isolation, staff permissions
cd frontend && npm run build
```
Then manually: register → add product/supplier/customer → purchase → receive → sale → payment → dashboard/reports → second account (isolation).

## 6. Fixing "Failed to fetch" / "Invalid or expired token"
- *Failed to fetch* = browser could not reach the API or CORS blocked it. Check: backend running on `VITE_API_URL`; the frontend origin is in `CORS_ORIGINS`
  (exact scheme+host+port); restart uvicorn after editing `.env`. The UI now says "Cannot reach the StockPilot API at …" for this case. 500 errors also carry CORS headers.
- *Invalid token*: backend must verify with the right key (see §2.3). Responses carry a `code` (`token_expired`, `token_invalid`, `server_misconfigured`).
  The frontend refreshes the Supabase session automatically (proactively and once on a 401) and only signs out if the refresh fails.

## 7. Architecture
- **Multi-tenancy**: every table has `business_id`; every query filters on it via `get_ctx` (user → active membership → business). `X-Business-ID` selects a business and is verified against membership.
  The backend connects as the DB owner (bypasses RLS), so RLS is enabled with *no policies* (`supabase/rls.sql`) to block direct REST access instead.
- **Stock integrity**: only `services/stock.move_stock` changes `products.current_stock`, always under a row lock (`SELECT … FOR UPDATE`) in the caller's transaction,
  writing an `inventory_transactions` row. Product editing cannot change stock. Purchases add stock only on *receive* (capped at ordered qty → no double receiving); sales deduct on completion and are rejected if stock is insufficient (whole transaction rolls back).
- **Money**: `Decimal`/`NUMERIC(14,2)`, half-up rounding per line. Line: `gross = qty×price; taxable = gross − discount; tax = taxable×rate; total = taxable + tax`. UI previews are informational; server totals win.
- **Payments**: recorded manually (Cash/UPI/Bank/Card/Other) against a sale or purchase; overpayment rejected; balances and sale status (Completed → Partially Paid → Paid) recomputed from payment rows. No payment gateway is integrated and nothing claims an online charge.
- **Documents**: invoices/POs/report PDFs via ReportLab (free; core font has no ₹ glyph so PDFs print “Rs.”), Excel via openpyxl, CSV (UTF-8 BOM). On-screen invoices use browser print styles.

### Roles & permissions
| | Admin | Staff (default) |
|---|---|---|
| Settings, staff, categories delete, deletes, cancellations, delete payments | ✅ | ❌ |
| Products / inventory / suppliers / customers / sales / payments (create+update) | ✅ | ✅ |
| Create or edit purchase orders (`purchases.write`) | ✅ | ❌ (grantable) |
| Receive stock (`purchases.receive`) | ✅ | ✅ |
| Reports (`reports.view`) | ✅ | ❌ (grantable) |
Admins can tick individual permissions per staff member under Settings → Staff.

### API summary (all under `/api`, Bearer token + optional `X-Business-ID`)
`GET /me` · `POST /business` · `POST /invites/{id}/accept` · `PUT /me/profile` · `GET|PUT /business` · `GET /staff`, `POST /staff/invites`, `DELETE /staff/invites/{id}`, `PUT /staff/{id}` ·
`/categories` CRUD · `/products` CRUD + `POST /products/{id}/image` · `/suppliers`, `/customers` CRUD (+ history, outstanding) ·
`/purchases` list/create/get/update(draft)/`submit`/`receive`/`cancel`/`pdf` · `/sales` list/create/get/update(draft)/`complete`/`cancel`/`pdf` ·
`/payments` list/create/delete · `/inventory/overview|transactions|stock-in|stock-out|adjust` · `/notifications` list/count/read/read-all ·
`/dashboard?days=` · `/reports/{sales|purchases|inventory|profit_loss|stock_valuation|low_stock|suppliers|customers|payments}?range=today|7d|30d|month|custom|all&format=json|csv|xlsx|pdf`

### Frontend routes
`/login /register /forgot-password /reset-password /onboarding` · `/` dashboard · `/products /inventory /purchases(/new,/:id,/:id/edit) /sales(/new,/:id,/:id/edit) /suppliers /customers /reports /notifications /settings`

## 8. Known limitations / external setup
- **Not yet executed** here: pytest, `npm install`, `npm run build`, browser testing (see top of this file).
- **Existing project**: this is a fresh, self-contained codebase. If you already have a StockPilot database, `alembic upgrade head` will *not* alter tables that already exist (`create_all(checkfirst=True)`); compare your schema with `backend/app/models.py` and write explicit migrations.
- **Staff invitations**: stored in the database and matched by verified email at sign-in; **no email is sent** (needs your own SMTP/Supabase invite flow). Share the sign-up link manually.
- **Google sign-in** (shown in the design mockup) is not implemented; it needs OAuth credentials configured in Supabase.
- Pickers load up to 200 active products; very large catalogs would need a searchable async picker.
- Payment reminders are generated when notifications are fetched (no background scheduler). Dates use `TZ_OFFSET_MINUTES` (default IST).
- PDF text uses the built-in Helvetica font (no ₹ glyph; prints “Rs.”). Embed a TTF font in `services/documents.py` if you want ₹ in PDFs.
- Product images: local `./uploads` by default; Supabase Storage if `SUPABASE_SERVICE_KEY` and a public bucket are configured.
