import { useNavigate } from 'react-router-dom'
import { AlertTriangle, Bell, CheckCheck, CreditCard, Receipt, ShoppingCart } from 'lucide-react'
import { api } from '../lib/api'
import { ago } from '../lib/format'
import { useToast } from '../context/ToastContext'
import { Empty, ErrorBox, PageHeader, Pager, Spinner, useList } from '../components/ui'

const ICON = { low_stock: AlertTriangle, out_of_stock: AlertTriangle, purchase: ShoppingCart, sale: Receipt, payment: CreditCard, payment_reminder: CreditCard }
const TONE = { low_stock: '#d97706', out_of_stock: '#dc2626', payment_reminder: '#dc2626', sale: '#16a34a', purchase: '#2563eb', payment: '#16a34a' }
const target = (n) => (n.ref_type === 'product' ? '/products' : n.ref_type === 'sale' ? `/sales/${n.ref_id}` : n.ref_type === 'purchase' ? `/purchases/${n.ref_id}` : null)

export default function Notifications() {
  const toast = useToast()
  const nav = useNavigate()
  const list = useList('/api/notifications', {}, 30)
  const ping = () => window.dispatchEvent(new Event('stockpilot:notifications'))
  const open = async (n) => {
    if (!n.is_read) { try { await api.post(`/api/notifications/${n.id}/read`) } catch (x) { toast.error(x.message) } ping() }
    const t = target(n); if (t) nav(t); else list.reload()
  }
  const readAll = async () => { try { await api.post('/api/notifications/read-all'); ping(); list.reload() } catch (x) { toast.error(x.message) } }
  return (
    <>
      <PageHeader title="Notifications" subtitle="Stock alerts, sales, purchases and payment reminders."><button className="btn" onClick={readAll}><CheckCheck size={16} /> Mark all as read</button></PageHeader>
      <div className="card flush">
        {list.loading && !list.items.length ? <Spinner /> : list.error ? <ErrorBox error={list.error} onRetry={list.reload} /> : list.items.length === 0 ? <Empty title="You’re all caught up" hint="Alerts appear here when stock runs low, payments fall due, or activity happens." /> :
          list.items.map((n) => { const I = ICON[n.type] || Bell; return (
            <div key={n.id} className="list-row" style={{ padding: '14px 18px', cursor: 'pointer', background: n.is_read ? undefined : '#f0fdf4' }} onClick={() => open(n)}>
              <div style={{ display: 'flex', gap: 12, alignItems: 'center' }}><I size={20} color={TONE[n.type] || '#6b7280'} /><div><b>{n.title}</b><div className="muted">{n.message}</div></div></div>
              <span className="muted" style={{ whiteSpace: 'nowrap' }}>{ago(n.created_at)}</span></div>) })}
        <Pager {...list} />
      </div>
    </>
  )
}
