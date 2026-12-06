import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { AlertTriangle, Package, ShoppingBag, ShoppingCart, Wallet } from 'lucide-react'
import { api } from '../lib/api'
import { ago, fdate, money, num, qty } from '../lib/format'
import { Badge, Empty, ErrorBox, PageHeader, Spinner, useAsync } from '../components/ui'
import { useAuth } from '../context/AuthContext'

const COLORS = ['#16a34a', '#2563eb', '#d97706', '#9333ea', '#0891b2', '#dc2626', '#64748b']
const short = (v) => (v >= 1e5 ? `${(v / 1e5).toFixed(1)}L` : v >= 1e3 ? `${(v / 1e3).toFixed(0)}k` : v)

function Stat({ icon: Icon, tone, label, value, sub }) {
  return <div className="card stat"><div className={`ico ${tone}`}><Icon size={22} /></div><div><div className="l">{label}</div><div className="v">{value}</div>{sub && <div className="muted" style={{ fontSize: 12 }}>{sub}</div>}</div></div>
}

export default function Dashboard() {
  const { business } = useAuth()
  const [days, setDays] = useState(30)
  const { data, loading, error, reload } = useAsync(() => api.get('/api/dashboard', { days }), [days])
  if (loading && !data) return <Spinner />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const s = data.stats
  const brandNew = s.total_products === 0 && s.period_sales === 0 && s.period_purchases === 0
  return (
    <>
      <PageHeader title="Dashboard" subtitle={`Here’s what’s happening with ${business?.name || 'your business'} today.`}>
        <select value={days} onChange={(e) => setDays(+e.target.value)} style={{ width: 'auto' }}>
          <option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option>
        </select>
      </PageHeader>
      {brandNew && (
        <div className="card" style={{ marginBottom: 16 }}>
          <Empty title="Welcome to StockPilot" hint="Start by adding your products, then record a purchase and a sale — your numbers will appear here."
            action={<Link className="btn primary" to="/products">Add your first product</Link>} />
        </div>)}
      <div className="grid g4">
        <Stat icon={Package} tone="blue" label="Total Products" value={num(s.total_products)} sub={`${qty(s.total_stock)} units in stock`} />
        <Stat icon={ShoppingCart} tone="green" label={`Sales (${days}d)`} value={money(s.period_sales)} sub={`Today ${money(s.today_sales)} · Month ${money(s.month_sales)}`} />
        <Stat icon={ShoppingBag} tone="amber" label={`Purchases (${days}d)`} value={money(s.period_purchases)} sub={`This month ${money(s.month_purchases)}`} />
        <Stat icon={AlertTriangle} tone="red" label="Low / Out of stock" value={`${s.low_stock_count} / ${s.out_of_stock_count}`} />
      </div>
      <div className="grid g4" style={{ marginTop: 16 }}>
        <Stat icon={Package} tone="green" label="Inventory value (cost)" value={money(s.inventory_value)} />
        <Stat icon={Wallet} tone="amber" label="To collect (customers)" value={money(s.receivable)} />
        <Stat icon={Wallet} tone="red" label="To pay (suppliers)" value={money(s.payable)} />
        <Stat icon={Package} tone="blue" label="Suppliers · Customers" value={`${s.total_suppliers} · ${s.total_customers}`} />
      </div>

      <div className="grid g2-1" style={{ marginTop: 16 }}>
        <div className="card">
          <h3>Sales vs purchases</h3>
          <ResponsiveContainer width="100%" height={260}>
            <AreaChart data={data.daily.map((r) => ({ ...r, date: fdate(r.date).slice(0, 6) }))}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="date" tick={{ fontSize: 11 }} interval="preserveStartEnd" />
              <YAxis tickFormatter={short} tick={{ fontSize: 11 }} width={44} /><Tooltip formatter={(v) => money(v)} /><Legend />
              <Area type="monotone" dataKey="sales" name="Sales" stroke="#16a34a" fill="#16a34a22" />
              <Area type="monotone" dataKey="purchases" name="Purchases" stroke="#2563eb" fill="#2563eb22" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
        <div className="card">
          <h3>Low stock alerts</h3>
          {data.low_stock_items.length === 0 ? <Empty title="All stocked up" hint="No product is below its minimum." /> :
            data.low_stock_items.map((p) => (
              <div className="list-row" key={p.id}><div><b>{p.name}</b><div className="muted">Stock: {qty(p.current_stock)} {p.unit}</div></div>
                <Badge value={Number(p.current_stock) <= 0 ? 'out' : 'low'} /></div>))}
          <p style={{ marginTop: 8 }}><Link to="/inventory">View inventory →</Link></p>
        </div>
      </div>

      <div className="grid g3" style={{ marginTop: 16 }}>
        <div className="card">
          <h3>Revenue trend (6 months)</h3>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={data.monthly}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 11 }} />
              <YAxis tickFormatter={short} tick={{ fontSize: 11 }} width={44} /><Tooltip formatter={(v) => money(v)} /><Legend />
              <Bar dataKey="sales" name="Sales" fill="#16a34a" radius={[4, 4, 0, 0]} /><Bar dataKey="purchases" name="Purchases" fill="#2563eb" radius={[4, 4, 0, 0]} /></BarChart>
          </ResponsiveContainer>
        </div>
        <div className="card">
          <h3>Top-selling products</h3>
          {data.top_products.length === 0 ? <Empty title="No sales yet" /> : (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart layout="vertical" data={data.top_products}><XAxis type="number" tickFormatter={short} tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="name" width={90} tick={{ fontSize: 11 }} /><Tooltip formatter={(v) => money(v)} />
                <Bar dataKey="revenue" name="Revenue" fill="#16a34a" radius={[0, 4, 4, 0]} /></BarChart>
            </ResponsiveContainer>)}
        </div>
        <div className="card">
          <h3>Stock distribution (by value)</h3>
          {data.stock_distribution.every((d) => d.value <= 0) ? <Empty title="No stock yet" /> : (
            <ResponsiveContainer width="100%" height={220}>
              <PieChart><Pie data={data.stock_distribution.filter((d) => d.value > 0)} dataKey="value" nameKey="category" outerRadius={80}>
                {data.stock_distribution.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}</Pie>
                <Tooltip formatter={(v) => money(v)} /><Legend /></PieChart>
            </ResponsiveContainer>)}
        </div>
      </div>

      <div className="grid g3" style={{ marginTop: 16 }}>
        <div className="card"><h3>Recent sales</h3>{data.recent_sales.length === 0 ? <Empty title="No sales yet" /> : data.recent_sales.map((x) => (
          <div className="list-row" key={x.id}><div><Link to={`/sales/${x.id}`}><b>{x.number}</b></Link><div className="muted">{x.customer_name} · {fdate(x.sale_date)}</div></div><b>{money(x.total)}</b></div>))}</div>
        <div className="card"><h3>Recent purchases</h3>{data.recent_purchases.length === 0 ? <Empty title="No purchases yet" /> : data.recent_purchases.map((x) => (
          <div className="list-row" key={x.id}><div><Link to={`/purchases/${x.id}`}><b>{x.number}</b></Link><div className="muted">{x.supplier_name} · {x.status}</div></div><b>{money(x.total)}</b></div>))}</div>
        <div className="card"><h3>Recent inventory activity</h3>{data.recent_transactions.length === 0 ? <Empty title="No stock movements yet" /> : data.recent_transactions.map((x) => (
          <div className="list-row" key={x.id}><div><b>{x.product_name}</b><div className="muted">{x.reason || x.kind} · {ago(x.created_at)}</div></div>
            <b style={{ color: Number(x.quantity) >= 0 ? '#16a34a' : '#dc2626' }}>{Number(x.quantity) > 0 ? '+' : ''}{qty(x.quantity)}</b></div>))}</div>
      </div>
    </>
  )
}
