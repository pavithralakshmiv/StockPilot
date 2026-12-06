-- Run in the Supabase SQL editor AFTER the Alembic migration.
-- StockPilot's FastAPI backend connects with the database owner role (the `postgres` user in your connection
-- string), which bypasses RLS, and it enforces tenant isolation itself (every query is filtered by business_id).
-- Enabling RLS with NO policies therefore blocks direct access through Supabase's public REST/GraphQL API
-- (anon / authenticated roles) without affecting the backend. Do NOT add permissive policies unless you also
-- expose these tables to the browser on purpose.
do $$
declare t text;
begin
  foreach t in array array['businesses','business_members','staff_invites','categories','products','suppliers',
    'customers','purchases','purchase_items','sales','sale_items','payments','inventory_transactions',
    'notifications','audit_logs']
  loop
    execute format('alter table public.%I enable row level security', t);
  end loop;
end $$;

-- Optional: public bucket for product images (only if you set SUPABASE_SERVICE_KEY on the backend)
-- insert into storage.buckets (id, name, public) values ('product-images', 'product-images', true) on conflict do nothing;
