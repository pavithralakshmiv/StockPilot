import { useEffect, useState } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import { api, inr } from '../services/api'
import { useAuth } from '../context/AuthContext'

const EMPTY = { name: '', sku: '', category: '', purchase_price: '', selling_price: '', min_stock: 0, opening_quantity: 0 }

export default function Products() {
  const { role } = useAuth()
  const [data, setData] = useState({ items: [], total: 0 })
  const [q, setQ] = useState(''); const [status, setStatus] = useState(''); const [page, setPage] = useState(1)
  const [form, setForm] = useState(null); const [err, setErr] = useState('')

  const load = () => api(`/products?page=${page}&q=${encodeURIComponent(q)}&status=${status}`).then(setData).catch((e) => setErr(e.message))
  useEffect(() => { load() }, [page, q, status])

  async function save(e) {
    e.preventDefault(); setErr('')
    try {
      await api('/products', { method: 'POST', body: { ...form, purchase_price: form.purchase_price || 0, selling_price: form.selling_price || 0,
        min_stock: +form.min_stock, opening_quantity: +form.opening_quantity } })
      setForm(null); load()
    } catch (x) { setErr(x.message) }
  }
  async function remove(p) {
    if (!confirm(`Delete "${p.name}"? This cannot be undone.`)) return
    try { await api(`/products/${p.id}`, { method: 'DELETE' }); load() } catch (x) { setErr(x.message) }
  }
  const f = (k) => ({ value: form[k], onChange: (e) => setForm({ ...form, [k]: e.target.value }) })

  return (
    <>
      <div className="page-head"><div><h1>Products</h1><p className="muted">Manage your product catalog.</p></div>
        <button className="btn primary" onClick={() => setForm(EMPTY)}><Plus size={15} /> Add Product</button></div>
      {err && <div className="error">{err}</div>}
      {form && (
        <form className="card grid" onSubmit={save}>
          <input required placeholder="Product name" {...f('name')} /><input required placeholder="SKU" {...f('sku')} />
          <input placeholder="Category" {...f('category')} />
          <input type="number" min="0" step="0.01" placeholder="Purchase price" {...f('purchase_price')} />
          <input type="number" min="0" step="0.01" placeholder="Selling price" {...f('selling_price')} />
          <input type="number" min="0" placeholder="Min stock" {...f('min_stock')} />
          <input type="number" min="0" placeholder="Opening quantity" {...f('opening_quantity')} />
          <div><button className="btn primary">Save</button> <button type="button" className="btn" onClick={() => setForm(null)}>Cancel</button></div>
        </form>)}
      <div className="toolbar">
        <input placeholder="Search name, SKU, barcode…" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />
        <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
          <option value="">All stock</option><option value="in">In stock</option><option value="low">Low stock</option><option value="out">Out of stock</option></select>
      </div>
      <div className="table-wrap"><table>
        <thead><tr><th>Product</th><th>SKU</th><th>Category</th><th>Price</th><th>Stock</th><th>Status</th><th></th></tr></thead>
        <tbody>
          {data.items.length === 0 && <tr><td colSpan="7" className="muted">No products found.</td></tr>}
          {data.items.map((p) => (
            <tr key={p.id}><td>{p.name}</td><td>{p.sku}</td><td>{p.category || '—'}</td><td>{inr(p.selling_price)}</td>
              <td>{p.quantity} {p.unit}</td>
              <td><span className={'pill ' + (p.stock_status === 'In Stock' ? 'ok' : 'bad')}>{p.stock_status}</span></td>
              <td>{role === 'admin' && <button className="icon" onClick={() => remove(p)} aria-label="Delete"><Trash2 size={15} /></button>}</td></tr>))}
        </tbody></table></div>
      <div className="pager muted">{data.total} products
        <button className="btn" disabled={page === 1} onClick={() => setPage(page - 1)}>Prev</button>
        <button className="btn" disabled={page * 20 >= data.total} onClick={() => setPage(page + 1)}>Next</button></div>
    </>
  )
}
