import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { Eye, EyeOff, TrendingUp } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export default function Login() {
  const { session, login, register } = useAuth()
  const nav = useNavigate()
  const [mode, setMode] = useState('login')
  const [show, setShow] = useState(false)
  const [f, setF] = useState({ email: '', password: '', confirm: '', businessName: '', ownerName: '', businessType: 'Retail' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  if (session) return <Navigate to="/" replace />
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  async function submit(e) {
    e.preventDefault(); setErr('')
    if (mode === 'register' && f.password !== f.confirm) return setErr('Passwords do not match')
    setBusy(true)
    try {
      mode === 'login' ? await login(f.email, f.password) : await register(f)
      nav('/')
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }

  return (
    <div className="auth">
      <div className="auth-brand">
        <TrendingUp size={48} color="#22c55e" /><h1>StockPilot</h1><p>Smart Inventory.<br />Better Business.</p>
      </div>
      <form className="auth-form" onSubmit={submit}>
        <h2>{mode === 'login' ? 'Welcome Back' : 'Create your account'}</h2>
        <p className="muted">{mode === 'login' ? 'Sign in to your account' : 'Set up your business in a minute'}</p>
        {mode === 'register' && <>
          <input required placeholder="Business name" value={f.businessName} onChange={set('businessName')} />
          <input required placeholder="Owner name" value={f.ownerName} onChange={set('ownerName')} />
          <select value={f.businessType} onChange={set('businessType')}>
            {['Retail', 'Wholesale', 'Distribution', 'Manufacturing', 'Other'].map((t) => <option key={t}>{t}</option>)}
          </select>
        </>}
        <input required type="email" placeholder="Email address" value={f.email} onChange={set('email')} />
        <div className="pw">
          <input required minLength={8} type={show ? 'text' : 'password'} placeholder="Password" value={f.password} onChange={set('password')} />
          <button type="button" className="icon" onClick={() => setShow(!show)}>{show ? <EyeOff size={16} /> : <Eye size={16} />}</button>
        </div>
        {mode === 'register' && <input required type="password" placeholder="Confirm password" value={f.confirm} onChange={set('confirm')} />}
        {err && <div className="error">{err}</div>}
        <button className="btn primary block" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}</button>
        <p className="muted center-text">
          {mode === 'login' ? "Don't have an account? " : 'Already registered? '}
          <a href="#" onClick={(e) => { e.preventDefault(); setMode(mode === 'login' ? 'register' : 'login'); setErr('') }}>
            {mode === 'login' ? 'Sign up' : 'Sign in'}</a>
        </p>
      </form>
    </div>
  )
}
