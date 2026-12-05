import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, inr } from '../services/api'

const RANGES = { 'Today': 1, 'Last 7 days': 7, 'Last 30 days': 30, 'Last 3 months': 90 }

export default function Dashboard() {
  const [range, setRange] = useState('Last 30 days')
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    const end = new Date(), start = new Date(Date.now() - RANGES[range] * 864e5)
    setD(null)
    api(`/dashboard/summary?start=${start.toISOString()}&end=${end.toISOString()}`).then(setD).catch((e) => setErr(e.message))
  }, [range])

  if (err) return <div className="error">{err}</div>
  if (!d) return <div className="muted">Loading…</div>
  const tiles = [
    ['Total Products', d.total_products], ['Total Sales', inr(d.total_sales)], ['Total Purchases', inr(d.total_purchases)],
    ['Low / Out of Stock', d.low_stock_count, d.low_stock_count > 0], ['Inventory Value', inr(d.inventory_value)],
    ['Revenue (ex-tax)', inr(d.revenue)], ['Cost of Goods Sold', inr(d.cost_of_goods_sold)], ['Gross Profit', inr(d.gross_profit)],
  ]
  return (
    <>
      <div className="page-head">
        <div><h1>Dashboard</h1><p className="muted">Here's what's happening with your business.</p></div>
        <select value={range} onChange={(e) => setRange(e.target.value)}>{Object.keys(RANGES).map((r) => <option key={r}>{r}</option>)}</select>
      </div>
      <div className="tiles">
        {tiles.map(([label, value, warn]) => (
          <div className="tile" key={label}><span className="muted">{label}</span><strong className={warn ? 'red' : ''}>{value}</strong></div>
        ))}
      </div>
      <section className="card">
        <h3>Sales vs Purchases</h3>
        {d.series.length === 0 ? <p className="muted">No sales or purchases in this period.</p> : (
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={d.series}><CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="date" fontSize={12} /><YAxis fontSize={12} /><Tooltip /><Legend />
              <Bar dataKey="sales" fill="#16a34a" /><Bar dataKey="purchases" fill="#2563eb" /></BarChart>
          </ResponsiveContainer>)}
      </section>
    </>
  )
}
