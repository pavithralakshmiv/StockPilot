import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Download, Plus, Printer } from 'lucide-react'
import { api, download } from '../lib/api'
import { fdate, money, qty, today } from '../lib/format'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import LineItems, { emptyItem } from '../components/LineItems'
import PayModal, { METHODS } from '../components/PayModal'
import { Badge, Confirm, DataTable, Empty, ErrorBox, Input, PageHeader, Pager, SearchBox, Select, Spinner, useAsync, useDebounced, useList } from '../components/ui'

const STATUSES = ['Draft', 'Completed', 'Partially Paid', 'Paid', 'Cancelled']

export function Sales() {
  const { can } = useAuth()
  const nav = useNavigate()
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const dq = useDebounced(q)
  const list = useList('/api/sales', { q: dq, status })
  const cols = [
    { label: 'Date', render: (s) => fdate(s.sale_date) }, { label: 'Invoice #', render: (s) => <b>{s.number}</b> }, { label: 'Customer', key: 'customer_name' },
    { label: 'Total', align: 'right', render: (s) => money(s.total) },
    { label: 'Balance', align: 'right', render: (s) => (Number(s.outstanding) > 0 && !['Cancelled', 'Draft'].includes(s.status) ? <span style={{ color: '#dc2626' }}>{money(s.outstanding)}</span> : '—') },
    { label: 'Status', render: (s) => <Badge value={s.status} /> },
  ]
  return (
    <>
      <PageHeader title="Sales & Billing" subtitle="Create bills and track sales.">
        {can('sales.write') && <Link className="btn primary" to="/sales/new"><Plus size={16} /> New Sale</Link>}
      </PageHeader>
      <div className="card flush">
        <div className="toolbar"><SearchBox value={q} onChange={setQ} placeholder="Search invoice or customer…" />
          <select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">All statuses</option>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select></div>
        <DataTable columns={cols} rows={list.items} loading={list.loading} error={list.error} onRetry={list.reload} onRowClick={(s) => nav(`/sales/${s.id}`)}
          empty={<Empty title="No sales yet" hint="Create your first invoice." action={can('sales.write') && <Link className="btn primary" to="/sales/new">New Sale</Link>} />} />
        <Pager {...list} />
      </div>
    </>
  )
}

export function SaleForm() {
  const { id } = useParams()
  const nav = useNavigate()
  const toast = useToast()
  const { business } = useAuth()
  const customers = useAsync(() => api.get('/api/customers', { limit: 500 }).then((d) => d.items), [])
  const products = useAsync(() => api.get('/api/products', { limit: 200, status: 'active' }).then((d) => d.items), [])
  const existing = useAsync(async () => (id ? api.get(`/api/sales/${id}`) : null), [id])
  const [f, setF] = useState({ customer_id: '', sale_date: today(), due_date: '', notes: '' })
  const [items, setItems] = useState([emptyItem()])
  const [pay, setPay] = useState({ amount: '', method: 'Cash', reference: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    const s = existing.data
    if (s) { setF({ customer_id: s.customer_id || '', sale_date: s.sale_date, due_date: s.due_date || '', notes: s.notes || '' });
      setItems(s.items.map((i) => ({ product_id: i.product_id, quantity: String(i.quantity), unit_price: String(i.unit_price), discount: String(i.discount), tax_rate: String(i.tax_rate) }))) }
  }, [existing.data])
  const save = async (status) => {
    setErr('')
    if (items.some((i) => !i.product_id)) return setErr('Select a product on every line.')
    setBusy(true)
    const body = { customer_id: f.customer_id || null, sale_date: f.sale_date, due_date: f.due_date || null, notes: f.notes || null, status,
      items: items.map((i) => ({ product_id: i.product_id, quantity: i.quantity, unit_price: i.unit_price, discount: i.discount || '0', tax_rate: i.tax_rate === '' ? null : i.tax_rate })),
      payment: status === 'Completed' && !id && Number(pay.amount) > 0 ? { amount: pay.amount, method: pay.method, reference: pay.reference || null } : null }
    try {
      const r = id ? await api.put(`/api/sales/${id}`, body) : await api.post('/api/sales', body)
      toast.success(`Invoice ${r.number} ${status === 'Draft' ? 'saved as draft' : 'created'}`); nav(`/sales/${r.id}`)
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  if (existing.loading || customers.loading || products.loading) return <Spinner />
  if (existing.error || customers.error || products.error) return <ErrorBox error={existing.error || customers.error || products.error} />
  if (id && existing.data && existing.data.status !== 'Draft') return <ErrorBox error={{ message: 'Only draft sales can be edited.' }} />
  return (
    <>
      <PageHeader title={id ? 'Edit draft sale' : 'New sale'} subtitle="Stock is deducted when the sale is completed." />
      <div className="card">
        <div className="form-grid" style={{ marginBottom: 16 }}>
          <Select label="Customer" value={f.customer_id} onChange={(e) => setF({ ...f, customer_id: e.target.value })}><option value="">Walk-in customer</option>{(customers.data || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>
          <Input label="Invoice date" type="date" required value={f.sale_date} onChange={(e) => setF({ ...f, sale_date: e.target.value })} />
          <Input label="Payment due date" type="date" value={f.due_date} onChange={(e) => setF({ ...f, due_date: e.target.value })} hint="Optional — creates a reminder when overdue" />
          <Input label="Notes" value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} />
        </div>
        <LineItems items={items} setItems={setItems} products={products.data || []} priceField="selling_price" defaultTax={business?.default_tax_rate} showStock />
        {!id && <div className="card" style={{ marginTop: 16, background: '#f9fafb' }}>
          <h3>Payment received now (optional)</h3>
          <div className="form-grid">
            <Input label="Amount (₹)" type="number" min="0" step="0.01" value={pay.amount} onChange={(e) => setPay({ ...pay, amount: e.target.value })} />
            <Select label="Method" value={pay.method} onChange={(e) => setPay({ ...pay, method: e.target.value })}>{METHODS.map((m) => <option key={m}>{m}</option>)}</Select>
            <Input label="Reference" value={pay.reference} onChange={(e) => setPay({ ...pay, reference: e.target.value })} /></div></div>}
        {err && <div className="alert err" style={{ marginTop: 12 }}>{err}</div>}
        <div className="actions" style={{ marginTop: 16, justifyContent: 'flex-end' }}>
          <button className="btn" onClick={() => nav(-1)}>Cancel</button>
          <button className="btn" disabled={busy} onClick={() => save('Draft')}>Save as draft</button>
          <button className="btn primary" disabled={busy} onClick={() => save('Completed')}>{busy ? 'Saving…' : 'Complete sale'}</button>
        </div>
      </div>
    </>
  )
}

export function SaleDetail() {
  const { id } = useParams()
  const toast = useToast()
  const { can, isAdmin, business } = useAuth()
  const { data: s, loading, error, reload } = useAsync(() => api.get(`/api/sales/${id}`), [id])
  const [modal, setModal] = useState(null)
  if (loading && !s) return <Spinner />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const act = async (path, msg) => { try { await api.post(`/api/sales/${id}/${path}`); toast.success(msg); setModal(null); reload() } catch (x) { toast.error(x.message); setModal(null) } }
  const billable = !['Draft', 'Cancelled'].includes(s.status)
  const methods = [...new Set(s.payments.map((p) => p.method))].join(', ')
  return (
    <>
      <PageHeader title={s.number} subtitle={`${s.customer_name} · ${fdate(s.sale_date)}`}>
        <Badge value={s.status} />
        <button className="btn no-print" onClick={() => window.print()}><Printer size={16} /> Print</button>
        <button className="btn no-print" onClick={() => download(`/api/sales/${id}/pdf`, {}, `${s.number}.pdf`).catch((x) => toast.error(x.message))}><Download size={16} /> PDF</button>
        {s.status === 'Draft' && can('sales.write') && <><Link className="btn" to={`/sales/${id}/edit`}>Edit</Link><button className="btn primary" onClick={() => act('complete', 'Sale completed')}>Complete sale</button></>}
        {billable && can('payments.write') && Number(s.outstanding) > 0 && <button className="btn primary" onClick={() => setModal('pay')}>Record payment</button>}
        {isAdmin && s.status !== 'Cancelled' && <button className="btn danger" onClick={() => setModal('cancel')}>Cancel</button>}
      </PageHeader>
      <div className="invoice">
        <div className="invoice-head">
          <div><b style={{ fontSize: 18 }}>{business?.name}</b><div className="muted" style={{ whiteSpace: 'pre-line' }}>{business?.address}{business?.phone && `\nPhone: ${business.phone}`}{business?.email && `\n${business.email}`}{business?.gstin && `\nGSTIN: ${business.gstin}`}</div></div>
          <div style={{ textAlign: 'right' }}><b style={{ fontSize: 18 }}>TAX INVOICE</b><div>No: {s.number}</div><div>Date: {fdate(s.sale_date)}</div></div>
        </div>
        <div style={{ marginBottom: 16 }}><b>Bill to</b><div>{s.customer?.name || 'Walk-in customer'}</div><div className="muted" style={{ whiteSpace: 'pre-line' }}>{s.customer?.address}{s.customer?.phone && `\nPhone: ${s.customer.phone}`}{s.customer?.gstin && `\nGSTIN: ${s.customer.gstin}`}</div></div>
        <div className="table-wrap"><table className="table"><thead><tr><th>#</th><th>Item</th><th>SKU</th><th className="right">Qty</th><th className="right">Unit price</th><th className="right">Disc.</th><th className="right">GST %</th><th className="right">Total</th></tr></thead><tbody>
          {s.items.map((i, k) => <tr key={i.id}><td>{k + 1}</td><td>{i.name}</td><td>{i.sku}</td><td className="right">{qty(i.quantity)}</td><td className="right">{money(i.unit_price)}</td><td className="right">{money(i.discount)}</td><td className="right">{qty(i.tax_rate)}</td><td className="right">{money(i.line_total)}</td></tr>)}</tbody></table></div>
        <div className="totals" style={{ marginTop: 14 }}>
          <div><span>Subtotal</span><span>{money(s.subtotal)}</span></div><div><span>Discount</span><span>− {money(s.discount_total)}</span></div><div><span>GST</span><span>{money(s.tax_total)}</span></div>
          <div className="grand"><span>Grand total</span><span>{money(s.total)}</span></div><div><span>Paid</span><span>{money(s.paid_amount)}</span></div><div><b>Outstanding</b><b>{money(s.outstanding)}</b></div>
          {methods && <div><span>Payment method</span><span>{methods}</span></div>}</div>
        {business?.terms && <div style={{ marginTop: 20 }}><b>Terms & conditions</b><p className="muted" style={{ whiteSpace: 'pre-line' }}>{business.terms}</p></div>}
      </div>
      <div className="card no-print" style={{ marginTop: 16 }}>
        <h3>Payments</h3>
        {s.payments.length === 0 ? <Empty title="No payments recorded" /> : s.payments.map((p) => (
          <div className="list-row" key={p.id}><div><b>{money(p.amount)}</b> · {p.method}<div className="muted">{fdate(p.paid_on)}{p.reference && ` · Ref ${p.reference}`}</div></div>
            {isAdmin && <button className="btn sm" onClick={() => setModal({ del: p })}>Delete</button>}</div>))}
      </div>
      {modal === 'pay' && <PayModal kind="sale" doc={s} onClose={() => setModal(null)} onDone={() => { setModal(null); reload() }} />}
      {modal === 'cancel' && <Confirm danger title="Cancel sale" confirmLabel="Cancel sale" message="Cancel this sale and return its items to stock? Sales with recorded payments must have the payments deleted first." onClose={() => setModal(null)} onConfirm={() => act('cancel', 'Sale cancelled')} />}
      {modal?.del && <Confirm danger title="Delete payment" confirmLabel="Delete" message={`Delete the ${money(modal.del.amount)} payment? The outstanding balance will increase.`} onClose={() => setModal(null)}
        onConfirm={async () => { try { await api.del(`/api/payments/${modal.del.id}`); toast.success('Payment deleted'); setModal(null); reload() } catch (x) { toast.error(x.message); setModal(null) } }} />}
    </>
  )
}
