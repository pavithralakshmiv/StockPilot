import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Download, Plus, Printer } from 'lucide-react'
import { api, download } from '../lib/api'
import { fdate, money, qty, today } from '../lib/format'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import LineItems, { emptyItem } from '../components/LineItems'
import PayModal from '../components/PayModal'
import { Badge, Confirm, DataTable, Empty, ErrorBox, Input, Modal, PageHeader, Pager, SearchBox, Select, Spinner, useAsync, useDebounced, useList } from '../components/ui'

const STATUSES = ['Draft', 'Pending', 'Partially Received', 'Received', 'Cancelled']

export function Purchases() {
  const { can } = useAuth()
  const nav = useNavigate()
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const dq = useDebounced(q)
  const list = useList('/api/purchases', { q: dq, status })
  const cols = [
    { label: 'Date', render: (p) => fdate(p.order_date) }, { label: 'PO #', render: (p) => <b>{p.number}</b> }, { label: 'Supplier', key: 'supplier_name' },
    { label: 'Items', align: 'right', key: 'item_count' }, { label: 'Total', align: 'right', render: (p) => money(p.total) },
    { label: 'Balance', align: 'right', render: (p) => (Number(p.outstanding) > 0 && p.status !== 'Cancelled' && p.status !== 'Draft' ? <span style={{ color: '#dc2626' }}>{money(p.outstanding)}</span> : '—') },
    { label: 'Status', render: (p) => <Badge value={p.status} /> },
  ]
  return (
    <>
      <PageHeader title="Purchases" subtitle="Manage purchase orders and supplier bills.">
        {can('purchases.write') && <Link className="btn primary" to="/purchases/new"><Plus size={16} /> New Purchase</Link>}
      </PageHeader>
      <div className="card flush">
        <div className="toolbar"><SearchBox value={q} onChange={setQ} placeholder="Search PO number or supplier…" />
          <select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">All statuses</option>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select></div>
        <DataTable columns={cols} rows={list.items} loading={list.loading} error={list.error} onRetry={list.reload} onRowClick={(p) => nav(`/purchases/${p.id}`)}
          empty={<Empty title="No purchase orders" hint="Create a purchase order to restock from a supplier." />} />
        <Pager {...list} />
      </div>
    </>
  )
}

export function PurchaseForm() {
  const { id } = useParams()
  const nav = useNavigate()
  const toast = useToast()
  const { business } = useAuth()
  const suppliers = useAsync(() => api.get('/api/suppliers', { limit: 500 }).then((d) => d.items), [])
  const products = useAsync(() => api.get('/api/products', { limit: 200, status: 'active' }).then((d) => d.items), [])
  const [f, setF] = useState({ supplier_id: '', order_date: today(), due_date: '', notes: '' })
  const [items, setItems] = useState([emptyItem()])
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const existing = useAsync(async () => (id ? api.get(`/api/purchases/${id}`) : null), [id])
  useEffect(() => {
    const p = existing.data
    if (p) { setF({ supplier_id: p.supplier_id, order_date: p.order_date, due_date: p.due_date || '', notes: p.notes || '' });
      setItems(p.items.map((i) => ({ product_id: i.product_id, quantity: String(i.quantity), unit_price: String(i.unit_price), discount: String(i.discount), tax_rate: String(i.tax_rate) }))) }
  }, [existing.data])
  const save = async (status) => {
    setErr('')
    if (!f.supplier_id) return setErr('Select a supplier.')
    if (items.some((i) => !i.product_id)) return setErr('Select a product on every line.')
    setBusy(true)
    const body = { supplier_id: f.supplier_id, order_date: f.order_date, due_date: f.due_date || null, notes: f.notes || null, status,
      items: items.map((i) => ({ product_id: i.product_id, quantity: i.quantity, unit_price: i.unit_price, discount: i.discount || '0', tax_rate: i.tax_rate === '' ? null : i.tax_rate })) }
    try {
      const r = id ? await api.put(`/api/purchases/${id}`, body) : await api.post('/api/purchases', body)
      toast.success(`Purchase order ${r.number} saved`); nav(`/purchases/${r.id}`)
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  if (existing.loading || suppliers.loading || products.loading) return <Spinner />
  if (existing.error || suppliers.error || products.error) return <ErrorBox error={existing.error || suppliers.error || products.error} />
  if (id && existing.data && existing.data.status !== 'Draft') return <ErrorBox error={{ message: 'Only draft purchase orders can be edited.' }} />
  return (
    <>
      <PageHeader title={id ? 'Edit purchase order' : 'New purchase order'} subtitle="Stock increases only when you receive the goods." />
      {(suppliers.data || []).length === 0 && <div className="alert warn" style={{ marginBottom: 12 }}>You have no suppliers yet. <Link to="/suppliers">Add a supplier</Link> first.</div>}
      <div className="card">
        <div className="form-grid" style={{ marginBottom: 16 }}>
          <Select label="Supplier" required value={f.supplier_id} onChange={(e) => setF({ ...f, supplier_id: e.target.value })}><option value="">Select supplier…</option>{(suppliers.data || []).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</Select>
          <Input label="Order date" type="date" required value={f.order_date} onChange={(e) => setF({ ...f, order_date: e.target.value })} />
          <Input label="Payment due date" type="date" value={f.due_date} onChange={(e) => setF({ ...f, due_date: e.target.value })} hint="Optional — creates a reminder when overdue" />
          <Input label="Notes" value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} />
        </div>
        <LineItems items={items} setItems={setItems} products={products.data || []} priceField="purchase_price" defaultTax={business?.default_tax_rate} />
        {err && <div className="alert err" style={{ marginTop: 12 }}>{err}</div>}
        <div className="actions" style={{ marginTop: 16, justifyContent: 'flex-end' }}>
          <button className="btn" onClick={() => nav(-1)}>Cancel</button>
          <button className="btn" disabled={busy} onClick={() => save('Draft')}>Save as draft</button>
          <button className="btn primary" disabled={busy} onClick={() => save('Pending')}>{busy ? 'Saving…' : 'Place order'}</button>
        </div>
      </div>
    </>
  )
}

function ReceiveModal({ po, onClose, onDone }) {
  const toast = useToast()
  const [vals, setVals] = useState(Object.fromEntries(po.items.map((i) => [i.id, String(i.remaining)])))
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async () => {
    const items = po.items.filter((i) => Number(vals[i.id]) > 0).map((i) => ({ item_id: i.id, quantity: vals[i.id] }))
    if (!items.length) return setErr('Enter a quantity to receive.')
    setBusy(true); setErr('')
    try { await api.post(`/api/purchases/${po.id}/receive`, { items }); toast.success('Stock received'); onDone() } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  return (
    <Modal title={`Receive stock — ${po.number}`} onClose={onClose} footer={<><button className="btn" onClick={onClose}>Cancel</button><button className="btn primary" disabled={busy} onClick={submit}>{busy ? 'Receiving…' : 'Confirm receipt'}</button></>}>
      <table className="items"><thead><tr><th>Product</th><th>Ordered</th><th>Received</th><th>Receive now</th></tr></thead><tbody>
        {po.items.map((i) => <tr key={i.id}><td>{i.product_name}</td><td>{qty(i.quantity)}</td><td>{qty(i.received_qty)}</td>
          <td><input type="number" min="0" max={i.remaining} step="any" disabled={Number(i.remaining) <= 0} value={vals[i.id]} onChange={(e) => setVals({ ...vals, [i.id]: e.target.value })} style={{ width: 100 }} /></td></tr>)}
      </tbody></table>
      {err && <div className="alert err" style={{ marginTop: 12 }}>{err}</div>}
    </Modal>
  )
}

export function PurchaseDetail() {
  const { id } = useParams()
  const nav = useNavigate()
  const toast = useToast()
  const { can, isAdmin, business } = useAuth()
  const { data: po, loading, error, reload } = useAsync(() => api.get(`/api/purchases/${id}`), [id])
  const [modal, setModal] = useState(null)
  if (loading && !po) return <Spinner />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const act = async (path, msg) => { try { await api.post(`/api/purchases/${id}/${path}`); toast.success(msg); setModal(null); reload() } catch (x) { toast.error(x.message); setModal(null) } }
  const open = po.status !== 'Cancelled' && po.status !== 'Draft'
  return (
    <>
      <PageHeader title={po.number} subtitle={`${po.supplier_name} · ${fdate(po.order_date)}`}>
        <Badge value={po.status} /> <Badge value={po.payment_status} />
        <button className="btn no-print" onClick={() => window.print()}><Printer size={16} /> Print</button>
        <button className="btn no-print" onClick={() => download(`/api/purchases/${id}/pdf`, {}, `${po.number}.pdf`).catch((x) => toast.error(x.message))}><Download size={16} /> PDF</button>
        {po.status === 'Draft' && can('purchases.write') && <><Link className="btn" to={`/purchases/${id}/edit`}>Edit</Link><button className="btn primary" onClick={() => act('submit', 'Order placed')}>Place order</button></>}
        {['Pending', 'Partially Received'].includes(po.status) && can('purchases.receive') && <button className="btn primary" onClick={() => setModal('receive')}>Receive stock</button>}
        {open && can('payments.write') && Number(po.outstanding) > 0 && <button className="btn" onClick={() => setModal('pay')}>Record payment</button>}
        {isAdmin && po.status !== 'Cancelled' && <button className="btn danger" onClick={() => setModal('cancel')}>Cancel order</button>}
      </PageHeader>
      <div className="invoice">
        <div className="invoice-head">
          <div><b style={{ fontSize: 16 }}>{business?.name}</b><div className="muted" style={{ whiteSpace: 'pre-line' }}>{business?.address}{business?.gstin && `\nGSTIN: ${business.gstin}`}</div></div>
          <div><b>Supplier</b><div>{po.supplier?.name}</div><div className="muted" style={{ whiteSpace: 'pre-line' }}>{po.supplier?.address}{po.supplier?.gstin && `\nGSTIN: ${po.supplier.gstin}`}</div></div>
        </div>
        <div className="table-wrap"><table className="table"><thead><tr><th>Product</th><th>SKU</th><th className="right">Ordered</th><th className="right">Received</th><th className="right">Unit price</th><th className="right">Disc.</th><th className="right">GST %</th><th className="right">Total</th></tr></thead><tbody>
          {po.items.map((i) => <tr key={i.id}><td>{i.product_name}</td><td>{i.sku}</td><td className="right">{qty(i.quantity)}</td><td className="right">{qty(i.received_qty)}</td><td className="right">{money(i.unit_price)}</td><td className="right">{money(i.discount)}</td><td className="right">{qty(i.tax_rate)}</td><td className="right">{money(i.line_total)}</td></tr>)}</tbody></table></div>
        <div className="totals" style={{ marginTop: 14 }}>
          <div><span>Subtotal</span><span>{money(po.subtotal)}</span></div><div><span>Discount</span><span>− {money(po.discount_total)}</span></div><div><span>GST</span><span>{money(po.tax_total)}</span></div>
          <div className="grand"><span>Total</span><span>{money(po.total)}</span></div><div><span>Paid</span><span>{money(po.paid_amount)}</span></div><div><b>Outstanding</b><b>{money(po.outstanding)}</b></div></div>
        {po.notes && <p className="muted">Notes: {po.notes}</p>}
      </div>
      <div className="card no-print" style={{ marginTop: 16 }}>
        <h3>Payments</h3>
        {po.payments.length === 0 ? <Empty title="No payments recorded" /> : po.payments.map((p) => (
          <div className="list-row" key={p.id}><div><b>{money(p.amount)}</b> · {p.method}<div className="muted">{fdate(p.paid_on)}{p.reference && ` · Ref ${p.reference}`}</div></div>
            {isAdmin && <button className="btn sm" onClick={() => setModal({ del: p })}>Delete</button>}</div>))}
      </div>
      {modal === 'receive' && <ReceiveModal po={po} onClose={() => setModal(null)} onDone={() => { setModal(null); reload() }} />}
      {modal === 'pay' && <PayModal kind="purchase" doc={po} onClose={() => setModal(null)} onDone={() => { setModal(null); reload() }} />}
      {modal === 'cancel' && <Confirm danger title="Cancel purchase order" confirmLabel="Cancel order" message="Cancel this order? Orders with received stock or payments cannot be cancelled." onClose={() => setModal(null)} onConfirm={() => act('cancel', 'Order cancelled')} />}
      {modal?.del && <Confirm danger title="Delete payment" confirmLabel="Delete" message={`Delete the ${money(modal.del.amount)} payment? The outstanding balance will increase.`} onClose={() => setModal(null)}
        onConfirm={async () => { try { await api.del(`/api/payments/${modal.del.id}`); toast.success('Payment deleted'); setModal(null); reload() } catch (x) { toast.error(x.message); setModal(null) } }} />}
    </>
  )
}
