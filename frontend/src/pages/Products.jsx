import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Image as ImageIcon, Pencil, Plus, Trash2 } from 'lucide-react'
import { api, assetUrl } from '../lib/api'
import { money, qty } from '../lib/format'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { Badge, Confirm, DataTable, Empty, Field, Input, Modal, PageHeader, Pager, SearchBox, Select, useAsync, useDebounced, useList } from '../components/ui'

const blank = { name: '', sku: '', barcode: '', category_id: '', description: '', unit: 'pcs', purchase_price: '', selling_price: '', tax_rate: '', min_stock: '0', opening_stock: '0', is_active: true }

function ProductForm({ product, categories, onClose, onSaved }) {
  const toast = useToast()
  const editing = Boolean(product)
  const [f, setF] = useState(editing ? { ...blank, ...Object.fromEntries(Object.entries(product).map(([k, v]) => [k, v ?? ''])) } : blank)
  const [file, setFile] = useState(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setErr('')
    if (Number(f.selling_price) < 0 || Number(f.purchase_price) < 0) return setErr('Prices cannot be negative.')
    const body = {
      name: f.name, sku: f.sku, barcode: f.barcode || null, category_id: f.category_id || null, description: f.description || null, unit: f.unit || 'pcs',
      purchase_price: f.purchase_price || '0', selling_price: f.selling_price || '0', tax_rate: f.tax_rate === '' ? null : f.tax_rate,
      min_stock: f.min_stock || '0', is_active: f.is_active,
    }
    if (!editing) body.opening_stock = f.opening_stock || '0'
    setBusy(true)
    try {
      const saved = editing ? await api.put(`/api/products/${product.id}`, body) : await api.post('/api/products', body)
      if (file) await api.upload(`/api/products/${saved.id}/image`, file)
      toast.success(editing ? 'Product updated' : 'Product added'); onSaved()
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  return (
    <Modal title={editing ? 'Edit product' : 'Add product'} onClose={onClose} wide footer={<>
      <button className="btn" onClick={onClose}>Cancel</button><button form="pform" className="btn primary" disabled={busy}>{busy ? 'Saving…' : 'Save product'}</button></>}>
      <form id="pform" onSubmit={submit} className="form-grid">
        <Input label="Product name" required value={f.name} onChange={set('name')} />
        <Input label="SKU" required value={f.sku} onChange={set('sku')} />
        <Input label="Barcode" value={f.barcode} onChange={set('barcode')} />
        <Select label="Category" value={f.category_id} onChange={set('category_id')}><option value="">— None —</option>{categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>
        <Input label="Purchase price (₹)" type="number" min="0" step="0.01" value={f.purchase_price} onChange={set('purchase_price')} />
        <Input label="Selling price (₹)" type="number" min="0" step="0.01" value={f.selling_price} onChange={set('selling_price')} />
        <Input label="GST %" type="number" min="0" max="100" step="0.01" hint="Leave blank to use the business default" value={f.tax_rate} onChange={set('tax_rate')} />
        <Input label="Unit" value={f.unit} onChange={set('unit')} hint="pcs, kg, box…" />
        <Input label="Minimum stock" type="number" min="0" step="any" hint="0 = use business low-stock threshold" value={f.min_stock} onChange={set('min_stock')} />
        {!editing ? <Input label="Opening stock" type="number" min="0" step="any" value={f.opening_stock} onChange={set('opening_stock')} />
          : <Field label="Current stock" hint="Change stock from Inventory so it is recorded"><input disabled value={qty(product.current_stock)} /></Field>}
        <div className="full"><Field label="Description"><textarea value={f.description} onChange={set('description')} /></Field></div>
        <Field label="Image (JPEG/PNG/WebP)"><input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setFile(e.target.files[0] || null)} /></Field>
        <label className="check" style={{ alignSelf: 'end' }}><input type="checkbox" checked={f.is_active} onChange={set('is_active')} /> Active</label>
        {err && <div className="full alert err">{err}</div>}
      </form>
    </Modal>
  )
}

export default function Products() {
  const { can, isAdmin } = useAuth()
  const toast = useToast()
  const [sp] = useSearchParams()
  const [q, setQ] = useState(sp.get('q') || '')
  const [cat, setCat] = useState('')
  const [status, setStatus] = useState('')
  const dq = useDebounced(q)
  useEffect(() => setQ(sp.get('q') || ''), [sp])
  const cats = useAsync(() => api.get('/api/categories'), [])
  const list = useList('/api/products', { q: dq, category_id: cat, status })
  const [edit, setEdit] = useState(null)
  const [del, setDel] = useState(null)
  const canWrite = can('products.write')
  const done = () => { setEdit(null); list.reload(); cats.reload() }

  const columns = [
    { label: 'Product', render: (p) => <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
      {p.image_url ? <img className="thumb" src={assetUrl(p.image_url)} alt="" /> : <span className="thumb"><ImageIcon size={18} /></span>}
      <div><b>{p.name}</b>{!p.is_active && <> <Badge value="Inactive" /></>}</div></div> },
    { label: 'SKU', key: 'sku' }, { label: 'Category', render: (p) => p.category_name || '—' },
    { label: 'Price', align: 'right', render: (p) => money(p.selling_price) },
    { label: 'Stock', align: 'right', render: (p) => `${qty(p.current_stock)} ${p.unit}` },
    { label: 'Status', render: (p) => <Badge value={p.stock_status} /> },
    { label: 'Actions', align: 'right', render: (p) => <span style={{ whiteSpace: 'nowrap' }}>
      {canWrite && <button className="icon-btn" onClick={() => setEdit(p)} aria-label="Edit"><Pencil size={16} /></button>}
      {isAdmin && <button className="icon-btn" onClick={() => setDel(p)} aria-label="Delete"><Trash2 size={16} /></button>}</span> },
  ]
  return (
    <>
      <PageHeader title="Products" subtitle="Manage your product catalog.">
        {canWrite && <button className="btn primary" onClick={() => setEdit({})}><Plus size={16} /> Add Product</button>}
      </PageHeader>
      <div className="card flush">
        <div className="toolbar">
          <SearchBox value={q} onChange={setQ} placeholder="Search name, SKU or barcode…" />
          <select value={cat} onChange={(e) => setCat(e.target.value)}><option value="">All categories</option>{(cats.data || []).map((c) => <option key={c.id} value={c.id}>{c.name} ({c.product_count})</option>)}</select>
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option><option value="ok">In stock</option><option value="low">Low stock</option><option value="out">Out of stock</option><option value="active">Active</option><option value="inactive">Inactive</option></select>
        </div>
        <DataTable columns={columns} rows={list.items} loading={list.loading} error={list.error} onRetry={list.reload}
          empty={<Empty title={dq || cat || status ? 'No products match your filters' : 'No products yet'} hint={dq || cat || status ? 'Try clearing the filters.' : 'Add your first product to get started.'}
            action={!dq && canWrite && <button className="btn primary" onClick={() => setEdit({})}>Add Product</button>} />} />
        <Pager {...list} />
      </div>
      {edit && <ProductForm product={edit.id ? edit : null} categories={cats.data || []} onClose={() => setEdit(null)} onSaved={done} />}
      {del && <Confirm danger title="Delete product" confirmLabel="Delete" message={`Delete “${del.name}”? Its history is kept for reports. Products with stock cannot be deleted.`}
        onClose={() => setDel(null)} onConfirm={async () => { try { await api.del(`/api/products/${del.id}`); toast.success('Product deleted'); setDel(null); list.reload() } catch (x) { toast.error(x.message); setDel(null) } }} />}
    </>
  )
}
