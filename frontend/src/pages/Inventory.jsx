import { useEffect, useState } from 'react'
import { api } from '../services/api'

export default function Inventory() {
  const [products, setProducts] = useState([]); const [rows, setRows] = useState([])
  const [f, setF] = useState({ product_id: '', movement_type: 'IN', quantity: '', reason: '', reference: '' })
  const [err, setErr] = useState('')
  const load = () => Promise.all([api('/products?page_size=100'), api('/inventory/movements')])
    .then(([p, m]) => { setProducts(p.items); setRows(m) }).catch((e) => setErr(e.message))
  useEffect(() => { load() }, [])
  const name = (id) => products.find((p) => p.id === id)?.name || `#${id}`

  async function submit(e) {
    e.preventDefault(); setErr('')
    try { await api('/inventory/movements', { method: 'POST', body: { ...f, product_id: +f.product_id, quantity: +f.quantity } })
      setF({ ...f, quantity: '', reason: '', reference: '' }); load() } catch (x) { setErr(x.message) }
  }
  return (
    <>
      <div className="page-head"><div><h1>Inventory</h1><p className="muted">Track stock movements and adjustments.</p></div></div>
      {err && <div className="error">{err}</div>}
      <form className="card grid" onSubmit={submit}>
        <select required value={f.product_id} onChange={(e) => setF({ ...f, product_id: e.target.value })}>
          <option value="">Select product</option>{products.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.quantity})</option>)}</select>
        <select value={f.movement_type} onChange={(e) => setF({ ...f, movement_type: e.target.value })}>
          <option value="IN">Stock In</option><option value="OUT">Stock Out</option><option value="ADJUST">Adjustment (set count)</option></select>
        <input required type="number" min="0" placeholder={f.movement_type === 'ADJUST' ? 'Counted quantity' : 'Quantity'} value={f.quantity} onChange={(e) => setF({ ...f, quantity: e.target.value })} />
        <input placeholder="Reason" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} />
        <input placeholder="Reference no." value={f.reference} onChange={(e) => setF({ ...f, reference: e.target.value })} />
        <div><button className="btn primary">Record movement</button></div>
      </form>
      <div className="table-wrap"><table>
        <thead><tr><th>Date</th><th>Type</th><th>Product</th><th>Change</th><th>Before → After</th><th>Reason / Ref</th></tr></thead>
        <tbody>
          {rows.length === 0 && <tr><td colSpan="6" className="muted">No movements yet.</td></tr>}
          {rows.map((m) => (
            <tr key={m.id}><td>{new Date(m.created_at).toLocaleString()}</td><td>{m.movement_type}</td><td>{name(m.product_id)}</td>
              <td className={m.quantity < 0 ? 'red' : 'green'}>{m.quantity > 0 ? '+' : ''}{m.quantity}</td>
              <td>{m.previous_stock} → {m.updated_stock}</td><td>{[m.reason, m.reference].filter(Boolean).join(' · ')}</td></tr>))}
        </tbody></table></div>
    </>
  )
}
