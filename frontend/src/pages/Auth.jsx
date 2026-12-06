import { useEffect, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Eye, EyeOff } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { api } from '../lib/api'
import * as sb from '../lib/supabase'
import { Input, Select, Spinner } from '../components/ui'
import { Logo } from '../components/Layout'

export const BUSINESS_TYPES = ['Retail shop', 'Wholesale', 'Distributor', 'Manufacturer', 'Restaurant / Café', 'Pharmacy', 'Other']

export function passwordProblem(p) {
  if (p.length < 8) return 'Password must be at least 8 characters.'
  if (!/[A-Za-z]/.test(p) || !/\d/.test(p)) return 'Password must include at least one letter and one number.'
  return null
}

function Shell({ title, subtitle, children }) {
  return (
    <div className="auth">
      <div className="auth-hero"><Logo size={72} /><h1>StockPilot</h1><p>Smart Inventory.<br />Better Business.</p></div>
      <div className="auth-form"><div style={{ width: '100%', maxWidth: 400 }}>
        <h1>{title}</h1><p className="muted" style={{ marginBottom: 18 }}>{subtitle}</p>{children}
      </div></div>
    </div>
  )
}
const ConfigWarning = () => !sb.configured && (
  <div className="alert warn" style={{ marginBottom: 12 }}>Supabase is not configured. Copy <code>frontend/.env.example</code> to <code>frontend/.env</code> and fill in VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY, then restart <code>npm run dev</code>.</div>
)

export function Login() {
  const { login, expired } = useAuth()
  const nav = useNavigate()
  const loc = useLocation()
  const [f, setF] = useState({ email: '', password: '' })
  const [show, setShow] = useState(false)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try { await login(f.email.trim(), f.password); nav(loc.state?.from || '/', { replace: true }) }
    catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  return (
    <Shell title="Welcome Back" subtitle="Sign in to your account">
      <ConfigWarning />
      {expired && <div className="alert warn" style={{ marginBottom: 12 }}>Your session expired. Please sign in again.</div>}
      <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <Input label="Email address" type="email" autoComplete="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
        <label className="field"><span>Password</span>
          <div style={{ position: 'relative' }}>
            <input type={show ? 'text' : 'password'} autoComplete="current-password" required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
            <button type="button" className="icon-btn" style={{ position: 'absolute', right: 4, top: 4 }} onClick={() => setShow(!show)} aria-label="Show password">{show ? <EyeOff size={18} /> : <Eye size={18} />}</button>
          </div>
        </label>
        <div style={{ textAlign: 'right' }}><Link to="/forgot-password">Forgot password?</Link></div>
        {err && <div className="alert err">{err}</div>}
        <button className="btn primary block" disabled={busy}>{busy ? 'Signing in…' : 'Sign In'}</button>
        <p className="center muted">Don’t have an account? <Link to="/register">Sign up</Link></p>
      </form>
    </Shell>
  )
}

export function Register() {
  const { register } = useAuth()
  const nav = useNavigate()
  const [f, setF] = useState({ name: '', owner_name: '', business_type: BUSINESS_TYPES[0], email: '', password: '', confirm: '' })
  const [err, setErr] = useState('')
  const [info, setInfo] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setErr('')
    const pw = passwordProblem(f.password)
    if (pw) return setErr(pw)
    if (f.password !== f.confirm) return setErr('Passwords do not match.')
    setBusy(true)
    try {
      const r = await register({ email: f.email.trim(), password: f.password, name: f.name.trim(), owner_name: f.owner_name.trim(), business_type: f.business_type })
      if (r.needsConfirmation) setInfo('Account created! Check your inbox and confirm your email, then sign in — your business will be set up automatically.')
      else nav('/', { replace: true })
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  if (info) return <Shell title="Almost there" subtitle=""><div className="alert ok">{info}</div><p style={{ marginTop: 16 }}><Link to="/login">Go to sign in</Link></p></Shell>
  return (
    <Shell title="Create your account" subtitle="Set up your business in a minute">
      <ConfigWarning />
      <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <Input label="Business name" required value={f.name} onChange={set('name')} />
        <Input label="Owner name" required value={f.owner_name} onChange={set('owner_name')} />
        <Select label="Business type" value={f.business_type} onChange={set('business_type')}>{BUSINESS_TYPES.map((t) => <option key={t}>{t}</option>)}</Select>
        <Input label="Email address" type="email" required autoComplete="email" value={f.email} onChange={set('email')} />
        <Input label="Password" type="password" required autoComplete="new-password" hint="8+ characters with a letter and a number" value={f.password} onChange={set('password')} />
        <Input label="Confirm password" type="password" required autoComplete="new-password" value={f.confirm} onChange={set('confirm')} />
        {err && <div className="alert err">{err}</div>}
        <button className="btn primary block" disabled={busy}>{busy ? 'Creating…' : 'Create account'}</button>
        <p className="center muted">Already registered? <Link to="/login">Sign in</Link></p>
      </form>
    </Shell>
  )
}

export function Forgot() {
  const [email, setEmail] = useState('')
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try { await sb.recover(email.trim()); setMsg('If an account exists for that email, a reset link is on its way.') }
    catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  return (
    <Shell title="Reset password" subtitle="We’ll email you a reset link">
      <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <Input label="Email address" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        {msg && <div className="alert ok">{msg}</div>}{err && <div className="alert err">{err}</div>}
        <button className="btn primary block" disabled={busy}>Send reset link</button>
        <p className="center"><Link to="/login">Back to sign in</Link></p>
      </form>
    </Shell>
  )
}

export function ResetPassword() {
  const nav = useNavigate()
  const toast = useToast()
  const [token, setToken] = useState(null)
  const [pw, setPw] = useState('')
  const [err, setErr] = useState('')
  useEffect(() => {
    const h = new URLSearchParams(window.location.hash.replace(/^#/, ''))
    if (h.get('access_token')) { setToken(h.get('access_token')); window.history.replaceState(null, '', window.location.pathname) }
  }, [])
  const submit = async (e) => {
    e.preventDefault()
    const p = passwordProblem(pw)
    if (p) return setErr(p)
    try { await sb.updatePassword(token, pw); toast.success('Password updated. Please sign in.'); nav('/login') } catch (x) { setErr(x.message) }
  }
  return (
    <Shell title="Choose a new password" subtitle="">
      {!token ? <div className="alert warn">This reset link is invalid or has expired. <Link to="/forgot-password">Request a new one</Link>.</div> : (
        <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <Input label="New password" type="password" required value={pw} onChange={(e) => setPw(e.target.value)} hint="8+ characters with a letter and a number" />
          {err && <div className="alert err">{err}</div>}
          <button className="btn primary block">Update password</button>
        </form>)}
    </Shell>
  )
}

export function Onboarding() {
  const { session, me, loading, businessId, loadMe, logout } = useAuth()
  const [f, setF] = useState({ name: '', owner_name: '', business_type: BUSINESS_TYPES[0] })
  const [err, setErr] = useState('')
  const nav = useNavigate()
  if (loading) return <Spinner />
  if (!session) return <Navigate to="/login" replace />
  if (businessId) return <Navigate to="/" replace />
  const create = async (e) => {
    e.preventDefault(); setErr('')
    try { await api.post('/api/business', f); await loadMe(); nav('/', { replace: true }) } catch (x) { setErr(x.message) }
  }
  const accept = async (id) => {
    try { await api.post(`/api/invites/${id}/accept`); await loadMe(); nav('/', { replace: true }) } catch (x) { setErr(x.message) }
  }
  return (
    <Shell title="Set up your workspace" subtitle="Create a business, or join one you were invited to">
      {me?.pending_invites?.map((i) => (
        <div key={i.id} className="alert ok" style={{ marginBottom: 12, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span>Invited to <b>{i.business_name}</b> as {i.role}</span><button className="btn primary sm" onClick={() => accept(i.id)}>Join</button>
        </div>))}
      <form onSubmit={create} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <Input label="Business name" required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
        <Input label="Owner name" required value={f.owner_name} onChange={(e) => setF({ ...f, owner_name: e.target.value })} />
        <Select label="Business type" value={f.business_type} onChange={(e) => setF({ ...f, business_type: e.target.value })}>{BUSINESS_TYPES.map((t) => <option key={t}>{t}</option>)}</Select>
        {err && <div className="alert err">{err}</div>}
        <button className="btn primary block">Create business</button>
        <button type="button" className="btn block" onClick={logout}>Sign out</button>
      </form>
    </Shell>
  )
}
