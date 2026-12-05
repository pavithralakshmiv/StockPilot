import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { BarChart3, Bell, ChevronDown, CircleHelp, Menu, Package, Search, Settings, ShoppingBag,
  ShoppingCart, Truck, Users, Warehouse, LayoutDashboard, TrendingUp } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const NAV = [
  ['/', 'Dashboard', LayoutDashboard], ['/products', 'Products', Package], ['/inventory', 'Inventory', Warehouse],
  ['/purchases', 'Purchases', ShoppingBag], ['/sales', 'Sales', ShoppingCart], ['/suppliers', 'Suppliers', Truck],
  ['/customers', 'Customers', Users], ['/reports', 'Reports', BarChart3], ['/settings', 'Settings', Settings],
]

export default function AppLayout() {
  const [open, setOpen] = useState(false)
  const { business, logout } = useAuth()
  return (
    <div className="shell">
      <aside className={'sidebar' + (open ? ' open' : '')} onClick={() => setOpen(false)}>
        <div className="brand"><TrendingUp size={22} color="#22c55e" /> StockPilot</div>
        <nav>
          {NAV.map(([to, label, Icon]) => (
            <NavLink key={to} to={to} end={to === '/'} className="nav"><Icon size={17} /> {label}</NavLink>
          ))}
        </nav>
        <NavLink to="/help" className="nav help"><CircleHelp size={17} /> Help &amp; Support</NavLink>
      </aside>
      {open && <div className="scrim" onClick={() => setOpen(false)} />}
      <div className="main">
        <header className="topbar">
          <button className="icon menu" onClick={() => setOpen(true)} aria-label="Menu"><Menu size={20} /></button>
          <div className="search"><Search size={16} /><input placeholder="Search products, sales, or anything…" /></div>
          <button className="icon" aria-label="Notifications"><Bell size={18} /></button>
          <div className="profile" title="Click to sign out" onClick={logout}>
            <span className="avatar">{(business?.name || 'SP').slice(0, 2).toUpperCase()}</span>
            <span className="hide-sm">{business?.name || 'Business'}</span><ChevronDown size={14} />
          </div>
        </header>
        <main className="content"><Outlet /></main>
      </div>
    </div>
  )
}
