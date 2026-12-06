// Minimal Supabase Auth (GoTrue) client using fetch — no extra dependency.
const URL_ = (import.meta.env.VITE_SUPABASE_URL || '').replace(/\/$/, '')
const KEY = import.meta.env.VITE_SUPABASE_ANON_KEY || ''
const STORE = 'stockpilot.session'

export const configured = Boolean(URL_ && KEY)

async function call(path, { method = 'POST', body, token } = {}) {
  if (!configured) throw new Error('Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in frontend/.env')
  let res
  try {
    res = await fetch(`${URL_}/auth/v1${path}`, {
      method,
      headers: { apikey: KEY, 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new Error('Cannot reach Supabase Auth. Check your internet connection and VITE_SUPABASE_URL.')
  }
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const msg = data.msg || data.error_description || data.message || data.error || `Auth error (${res.status})`
    const e = new Error(friendly(msg))
    e.status = res.status
    throw e
  }
  return data
}

function friendly(m) {
  if (/invalid login credentials/i.test(m)) return 'Incorrect email or password.'
  if (/email not confirmed/i.test(m)) return 'Please confirm your email address first (check your inbox).'
  if (/already registered/i.test(m)) return 'An account with this email already exists. Try signing in.'
  if (/rate limit/i.test(m)) return 'Too many attempts. Please wait a minute and try again.'
  return m
}

export function toSession(d) {
  if (!d?.access_token) return null
  return {
    access_token: d.access_token,
    refresh_token: d.refresh_token,
    expires_at: d.expires_at || Math.floor(Date.now() / 1000) + (d.expires_in || 3600),
    user: d.user,
  }
}
export const loadSession = () => {
  try { return JSON.parse(localStorage.getItem(STORE)) } catch { return null }
}
export const saveSession = (s) => (s ? localStorage.setItem(STORE, JSON.stringify(s)) : localStorage.removeItem(STORE))

export const signUp = (email, password, data) => call('/signup', { body: { email, password, data } })
export const signIn = async (email, password) => toSession(await call('/token?grant_type=password', { body: { email, password } }))
export const refresh = async (refresh_token) => toSession(await call('/token?grant_type=refresh_token', { body: { refresh_token } }))
export const signOutRemote = (token) => call('/logout', { token }).catch(() => {})
export const recover = (email) => call('/recover', { body: { email, redirect_to: `${window.location.origin}/reset-password` } })
export const updatePassword = (token, password) => call('/user', { method: 'PUT', token, body: { password } })
export const verifyPassword = (email, password) => call('/token?grant_type=password', { body: { email, password } })
