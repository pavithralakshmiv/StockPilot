import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Bell, BarChart3, Boxes, ClipboardList, LayoutDashboard, LogOut, Menu, Package, Receipt, Settings, ShoppingCart, Truck, Users } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { api } from '../lib/api'

const NAV = [
  ['/', 'Dashboard', LayoutDashboard, true], ['/products', 'Products', Package], ['/inventory', 'Inventory', Boxes],
  ['/purchases', 'Purchases', ShoppingCart], ['/sales', 'Sales', Receipt], ['/suppliers', 'Suppliers', Truck],
  ['/customers', 'Customers', Users], ['/reports', 'Reports', BarChart3, false, 'reports.view'],
  ['/notifications', 'Notifications', Bell], ['/settings', 'Settings', Settings],
]

export function Logo({ size = 22 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden><path d="M4 26h5v-7H4zm9 0h5V13h-5zm9 0h5V5h-5z" fill="#22c55e" /></svg>
  )
}

export default function Layout() {
  const { business, me, businessId, logout, can, switchBusiness } = useAuth()
  const [open, setOpen] = useState(false)
  const [menu, setMenu] = useState(false)
  const [unread, setUnread] = useState(0)
  const [q, setQ] = useState('')
  const nav = useNavigate()
  const loc = useLocation()
  const ref = useRef()

  useEffect(() => setOpen(false), [loc.pathname])
  useEffect(() => {
    let live = true
    const tick = () => api.get('/api/notifications/count').then((d) => live && setUnread(d.unread)).catch(() => {})
    tick()
    const t = setInterval(tick, 60000)
    window.addEventListener('stockpilot:notifications', tick)
    return () => { live = false; clearInterval(t); window.removeEventListener('stockpilot:notifications', tick) }
  }, [businessId, loc.pathname])
  useEffect(() => {
    const f = (e) => ref.current && !ref.current.contains(e.target) && setMenu(false)
    document.addEventListener('mousedown', f)
    return () => document.removeEventListener('mousedown', f)
  }, [])

  const m = me?.memberships.find((x) => x.business_id === businessId)
  const initials = (m?.full_name || me?.user.email || '?').split(/\s+/).map((s) => s[0]).slice(0, 2).join('').toUpperCase()

  return (
    <div className="app">
      <aside className={`sidebar ${open ? 'open' : ''}`}>
        <div className="brand"><Logo size={26} /> StockPilot</div>
        <nav className="nav">
          {NAV.filter(([, , , , perm]) => !perm || can(perm)).map(([to, label, Icon, end]) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => (isActive ? 'active' : '')}><Icon size={18} />{label}</NavLink>
          ))}
        </nav>
        <div className="side-foot">{business?.name}<br />{m?.role === 'admin' ? 'Admin' : 'Staff'}</div>
      </aside>
      <div className="main">
        <header className="topbar no-print">
          <button className="icon-btn menu-btn" onClick={() => setOpen((o) => !o)} aria-label="Menu"><Menu size={20} /></button>
          <input className="search" type="search" placeholder="Search products by name, SKU or barcode…" value={q}
            onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && q.trim() && (nav(`/products?q=${encodeURIComponent(q.trim())}`), setQ(''))} />
          <div className="spacer" />
          <button className="icon-btn bell" onClick={() => nav('/notifications')} aria-label="Notifications">
            <Bell size={20} />{unread > 0 && <span className="dot">{unread > 99 ? '99+' : unread}</span>}
          </button>
          <div className="user" ref={ref}>
            <button className="user-btn" onClick={() => setMenu((v) => !v)}><span className="avatar">{initials}</span><span className="hide-m">{m?.full_name || 'Account'}</span></button>
            {menu && (
              <div className="menu">
                <div className="menu-label">{me?.user.email}</div>
                {me?.memberships.length > 1 && me.memberships.map((x) => (
                  <button key={x.business_id} onClick={() => { setMenu(false); switchBusiness(x.business_id).then(() => nav('/')) }}>
                    {x.business_id === businessId ? '✓ ' : ''}{x.business_name}
                  </button>
                ))}
                <button onClick={() => { setMenu(false); nav('/settings') }}>Settings</button>
                <button onClick={() => { setMenu(false); logout() }}><LogOut size={14} style={{ verticalAlign: -2 }} /> Sign out</button>
              </div>
            )}
          </div>
        </header>
        <main className="content"><Outlet /></main>
      </div>
    </div>
  )
}
