import { Plus, Trash2 } from 'lucide-react'
import { money, qty, r2 } from '../lib/format'

// UI preview of totals; the server recomputes with Decimal and is authoritative.
export function previewTotals(items, products, defaultTax) {
  let sub = 0, disc = 0, tax = 0
  const lines = items.map((it) => {
    const p = products.find((x) => x.id === it.product_id)
    const rate = it.tax_rate !== '' && it.tax_rate != null ? Number(it.tax_rate) : p?.tax_rate != null ? Number(p.tax_rate) : Number(defaultTax || 0)
    const gross = r2(Number(it.quantity || 0) * Number(it.unit_price || 0))
    const d = r2(Number(it.discount || 0))
    const t = r2((gross - d) * rate / 100)
    sub += gross; disc += d; tax += t
    return { gross, d, t, total: r2(gross - d + t), rate }
  })
  return { lines, sub: r2(sub), disc: r2(disc), tax: r2(tax), total: r2(sub - disc + tax) }
}

export const emptyItem = () => ({ product_id: '', quantity: '1', unit_price: '', discount: '0', tax_rate: '' })

export default function LineItems({ items, setItems, products, priceField, defaultTax, showStock }) {
  const pv = previewTotals(items, products, defaultTax)
  const upd = (i, patch) => setItems(items.map((it, k) => (k === i ? { ...it, ...patch } : it)))
  const pick = (i, id) => {
    const p = products.find((x) => x.id === id)
    upd(i, { product_id: id, unit_price: p ? String(p[priceField]) : '' })
  }
  return (
    <>
      <div className="table-wrap">
        <table className="items">
          <thead><tr><th style={{ minWidth: 220 }}>Product</th><th>Qty</th><th>Unit price (₹)</th><th>Discount (₹)</th><th>GST %</th><th className="right">Line total</th><th /></tr></thead>
          <tbody>
            {items.map((it, i) => {
              const p = products.find((x) => x.id === it.product_id)
              return (
                <tr key={i}>
                  <td><select value={it.product_id} onChange={(e) => pick(i, e.target.value)} required>
                    <option value="">Select product…</option>
                    {products.map((x) => <option key={x.id} value={x.id}>{x.name} ({x.sku}){showStock ? ` — ${qty(x.current_stock)} in stock` : ''}</option>)}</select>
                    {showStock && p && Number(it.quantity) > Number(p.current_stock) && <small className="err">Only {qty(p.current_stock)} available</small>}</td>
                  <td><input type="number" min="0.001" step="any" required value={it.quantity} onChange={(e) => upd(i, { quantity: e.target.value })} style={{ width: 90 }} /></td>
                  <td><input type="number" min="0" step="0.01" required value={it.unit_price} onChange={(e) => upd(i, { unit_price: e.target.value })} style={{ width: 120 }} /></td>
                  <td><input type="number" min="0" step="0.01" value={it.discount} onChange={(e) => upd(i, { discount: e.target.value })} style={{ width: 110 }} /></td>
                  <td><input type="number" min="0" max="100" step="0.01" placeholder={String(pv.lines[i].rate)} value={it.tax_rate} onChange={(e) => upd(i, { tax_rate: e.target.value })} style={{ width: 80 }} /></td>
                  <td className="right"><b>{money(pv.lines[i].total)}</b></td>
                  <td><button type="button" className="icon-btn" disabled={items.length === 1} onClick={() => setItems(items.filter((_, k) => k !== i))} aria-label="Remove line"><Trash2 size={16} /></button></td>
                </tr>)
            })}
          </tbody>
        </table>
      </div>
      <button type="button" className="btn sm" style={{ marginTop: 8 }} onClick={() => setItems([...items, emptyItem()])}><Plus size={14} /> Add line</button>
      <div className="totals" style={{ marginTop: 14 }}>
        <div><span>Subtotal</span><span>{money(pv.sub)}</span></div><div><span>Discount</span><span>− {money(pv.disc)}</span></div>
        <div><span>GST</span><span>{money(pv.tax)}</span></div><div className="grand"><span>Grand total</span><span>{money(pv.total)}</span></div>
      </div>
    </>
  )
}
