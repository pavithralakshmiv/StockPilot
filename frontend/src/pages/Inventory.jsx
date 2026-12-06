import { useState } from 'react'
import { Download } from 'lucide-react'
import { api, download } from '../lib/api'
import { fdatetime, money, qty } from '../lib/format'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { Badge, DataTable, Empty, Input, Modal, PageHeader, Pager, SearchBox, Select, useAsync, useDebounced, useList } from '../components/ui'

function MoveModal({ mode, products, product, onClose, onDone }) {
  const toast = useToast()
  const [f, setF] = useState({ product_id: product?.id || '', quantity: '', new_quantity: '', reason: '', unit_cost: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const cur = products.find((p) => p.id === f.product_id)
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try {
      if (mode === 'adjust') await api.post('/api/inventory/adjust', { product_id: f.product_id, new_quantity: f.new_quantity, reason: f.reason })
      else await api.post(`/api/inventory/stock-${mode}`, { product_id: f.product_id, quantity: f.quantity, reason: f.reason || null, unit_cost: mode === 'in' && f.unit_cost ? f.unit_cost : null })
      toast.success('Stock updated'); onDone()
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  const title = { in: 'Stock in', out: 'Stock out', adjust: 'Adjust stock (physical count)' }[mode]
  return (
    <Modal title={title} onClose={onClose} footer={<><button className="btn" onClick={onClose}>Cancel</button><button form="mform" className="btn primary" disabled={busy}>{busy ? 'Saving…' : 'Save'}</button></>}>
      <form id="mform" onSubmit={submit} style={{ display: 'grid', gap: 14 }}>
        <Select label="Product" required value={f.product_id} onChange={set('product_id')}><option value="">Select a product…</option>{products.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.sku}) — {qty(p.current_stock)} {p.unit}</option>)}</Select>
        {mode === 'adjust'
          ? <Input label={`Counted quantity${cur ? ` (system: ${qty(cur.current_stock)})` : ''}`} required type="number" min="0" step="any" value={f.new_quantity} onChange={set('new_quantity')} />
          : <Input label="Quantity" required type="number" min="0.001" step="any" value={f.quantity} onChange={set('quantity')} />}
        {mode === 'in' && <Input label="Unit cost (₹, optional)" type="number" min="0" step="0.01" value={f.unit_cost} onChange={set('unit_cost')} />}
        <Input label={mode === 'adjust' ? 'Reason' : 'Remarks'} required={mode === 'adjust'} value={f.reason} onChange={set('reason')} hint={mode === 'adjust' ? 'e.g. Cycle count, damaged goods' : ''} />
        {err && <div className="alert err">{err}</div>}
      </form>
    </Modal>
  )
}

export default function Inventory() {
  const { can } = useAuth()
  const [tab, setTab] = useState('overview')
  const [modal, setModal] = useState(null)
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const [kind, setKind] = useState('')
  const dq = useDebounced(q)
  const overview = useList('/api/inventory/overview', { q: dq, status })
  const txns = useList('/api/inventory/transactions', { q: dq, kind })
  const prods = useAsync(() => api.get('/api/products', { limit: 200, status: 'active' }).then((d) => d.items), [overview.items])
  const done = () => { setModal(null); overview.reload(); txns.reload() }
  const sum = overview.extra?.summary
  const canWrite = can('inventory.write')

  const oCols = [
    { label: 'Product', render: (p) => <b>{p.name}</b> }, { label: 'SKU', key: 'sku' }, { label: 'Category', render: (p) => p.category_name || '—' },
    { label: 'Stock', align: 'right', render: (p) => `${qty(p.current_stock)} ${p.unit}` }, { label: 'Min', align: 'right', render: (p) => qty(p.min_stock) },
    { label: 'Value (cost)', align: 'right', render: (p) => money(p.stock_value) }, { label: 'Status', render: (p) => <Badge value={p.stock_status} /> },
    ...(canWrite ? [{ label: '', align: 'right', render: (p) => <button className="btn sm" onClick={() => setModal({ mode: 'adjust', product: p })}>Adjust</button> }] : []),
  ]
  const tCols = [
    { label: 'Date', render: (t) => fdatetime(t.created_at) }, { label: 'Type', render: (t) => <Badge value={t.kind} tone={t.kind === 'out' ? 'red' : t.kind === 'in' ? 'green' : 'blue'} /> },
    { label: 'Product', render: (t) => <>{t.product_name} <span className="muted">({t.sku})</span></> },
    { label: 'Qty', align: 'right', render: (t) => <b style={{ color: Number(t.quantity) >= 0 ? '#16a34a' : '#dc2626' }}>{Number(t.quantity) > 0 ? '+' : ''}{qty(t.quantity)}</b> },
    { label: 'Balance', align: 'right', render: (t) => qty(t.balance_after) }, { label: 'Remarks', render: (t) => t.reason || '—' },
  ]
  return (
    <>
      <PageHeader title="Inventory" subtitle="Track stock movements and adjustments.">
        {can('reports.view') && <button className="btn" onClick={() => download('/api/reports/stock_valuation', { range: 'all', format: 'xlsx' }, 'stock-valuation.xlsx').catch(() => {})}><Download size={16} /> Export valuation</button>}
        {canWrite && <><button className="btn" onClick={() => setModal({ mode: 'out' })}>Stock Out</button><button className="btn primary" onClick={() => setModal({ mode: 'in' })}>Stock In</button></>}
      </PageHeader>
      {sum && <div className="grid g4" style={{ marginBottom: 16 }}>
        <div className="card"><div className="muted">Units in stock</div><div className="v" style={{ fontSize: 22, fontWeight: 700 }}>{qty(sum.units)}</div></div>
        <div className="card"><div className="muted">Stock value (cost)</div><div style={{ fontSize: 22, fontWeight: 700 }}>{money(sum.cost_value)}</div></div>
        <div className="card"><div className="muted">Low stock</div><div style={{ fontSize: 22, fontWeight: 700, color: '#d97706' }}>{sum.low}</div></div>
        <div className="card"><div className="muted">Out of stock</div><div style={{ fontSize: 22, fontWeight: 700, color: '#dc2626' }}>{sum.out}</div></div></div>}
      <div className="tabs">{[['overview', 'Stock overview'], ['history', 'Transaction history']].map(([k, l]) => <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}</div>
      <div className="card flush">
        <div className="toolbar">
          <SearchBox value={q} onChange={setQ} placeholder="Search inventory…" />
          {tab === 'overview' ? <select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">All stock levels</option><option value="ok">In stock</option><option value="low">Low stock</option><option value="out">Out of stock</option></select>
            : <select value={kind} onChange={(e) => setKind(e.target.value)}><option value="">All movements</option><option value="in">Stock in</option><option value="out">Stock out</option><option value="adjustment">Adjustments</option></select>}
        </div>
        {tab === 'overview'
          ? <><DataTable columns={oCols} rows={overview.items} loading={overview.loading} error={overview.error} onRetry={overview.reload} empty={<Empty title="No products found" hint="Add products first from the Products page." />} /><Pager {...overview} /></>
          : <><DataTable columns={tCols} rows={txns.items} loading={txns.loading} error={txns.error} onRetry={txns.reload} empty={<Empty title="No stock movements yet" hint="Every receive, sale and adjustment is recorded here." />} /><Pager {...txns} /></>}
      </div>
      {modal && <MoveModal mode={modal.mode} product={modal.product} products={prods.data || []} onClose={() => setModal(null)} onDone={done} />}
    </>
  )
}
