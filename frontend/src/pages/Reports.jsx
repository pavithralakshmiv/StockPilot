import { useState } from 'react'
import { Download } from 'lucide-react'
import { api, download } from '../lib/api'
import { fdate, fdatetime, money, qty, today } from '../lib/format'
import { useToast } from '../context/ToastContext'
import { DataTable, Empty, PageHeader, useAsync } from '../components/ui'

const TYPES = [['sales', 'Sales'], ['purchases', 'Purchases'], ['inventory', 'Inventory'], ['profit_loss', 'Profit & Loss'], ['stock_valuation', 'Stock valuation'], ['low_stock', 'Low stock'], ['suppliers', 'Suppliers'], ['customers', 'Customers'], ['payments', 'Payments']]
const RANGES = [['today', 'Today'], ['7d', 'Last 7 days'], ['30d', 'Last 30 days'], ['month', 'This month'], ['custom', 'Custom range'], ['all', 'All time']]

const fmt = (v, t) => v == null ? '—' : t === 'money' ? money(v) : t === 'qty' ? qty(v) : t === 'date' ? fdate(v) : t === 'datetime' ? fdatetime(v) : t === 'int' ? String(v) : String(v)

export default function Reports() {
  const toast = useToast()
  const [kind, setKind] = useState('sales')
  const [range, setRange] = useState('30d')
  const [start, setStart] = useState(today())
  const [end, setEnd] = useState(today())
  const params = { range, ...(range === 'custom' ? { start, end } : {}) }
  const { data, loading, error, reload } = useAsync(() => (range === 'custom' && (!start || !end || start > end) ? Promise.resolve(null) : api.get(`/api/reports/${kind}`, params)), [kind, range, start, end])
  const exp = (format) => download(`/api/reports/${kind}`, { ...params, format }, `${kind}-report.${format}`).catch((x) => toast.error(x.message))
  const cols = (data?.columns || []).map((c) => ({ label: c.label, key: c.key, align: ['money', 'qty', 'int'].includes(c.type) ? 'right' : undefined, render: (r) => fmt(r[c.key], c.type) }))
  return (
    <>
      <PageHeader title="Reports" subtitle="Analyze your business performance from real transactions.">
        <button className="btn" onClick={() => exp('csv')}><Download size={16} /> CSV</button>
        <button className="btn" onClick={() => exp('xlsx')}><Download size={16} /> Excel</button>
        <button className="btn" onClick={() => exp('pdf')}><Download size={16} /> PDF</button>
      </PageHeader>
      <div className="tabs">{TYPES.map(([k, l]) => <button key={k} className={kind === k ? 'on' : ''} onClick={() => setKind(k)}>{l}</button>)}</div>
      <div className="card flush">
        <div className="toolbar">
          <select value={range} onChange={(e) => setRange(e.target.value)}>{RANGES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
          {range === 'custom' && <><input type="date" value={start} max={end} onChange={(e) => setStart(e.target.value)} style={{ width: 'auto' }} /><span>to</span><input type="date" value={end} min={start} onChange={(e) => setEnd(e.target.value)} style={{ width: 'auto' }} /></>}
          {kind === 'stock_valuation' || kind === 'low_stock' ? <span className="muted">Shows current stock (date range does not apply)</span> : null}
        </div>
        {data?.summary && <div className="grid g4" style={{ padding: 14 }}>{data.summary.map((s) => <div className="card" key={s.label}><div className="muted">{s.label}</div><b style={{ fontSize: 18 }}>{fmt(s.value, s.type)}</b></div>)}</div>}
        <DataTable columns={cols} rows={data?.rows || []} loading={loading} error={error} onRetry={reload} rowKey={(r) => JSON.stringify(r)} empty={<Empty title="No data for this period" hint="Try a wider date range." />} />
      </div>
    </>
  )
}
