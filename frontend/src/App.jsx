import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './context/AuthContext'
import AppLayout from './layouts/AppLayout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Products from './pages/Products'
import Inventory from './pages/Inventory'
import Soon from './pages/Soon'

function Protected({ children }) {
  const { session, loading } = useAuth()
  if (loading) return <div className="center muted">Loading…</div>
  return session ? children : <Navigate to="/login" replace />
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Protected><AppLayout /></Protected>}>
        <Route index element={<Dashboard />} />
        <Route path="products" element={<Products />} />
        <Route path="inventory" element={<Inventory />} />
        {['purchases', 'sales', 'suppliers', 'customers', 'reports', 'settings', 'help'].map((p) => (
          <Route key={p} path={p} element={<Soon name={p} />} />
        ))}
      </Route>
    </Routes>
  )
}
