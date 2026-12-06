import * as sb from './supabase'

export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(message, status, code) { super(message); this.status = status; this.code = code }
}

let hooks = { getSession: () => null, setSession: () => {}, onExpired: () => {}, getBusinessId: () => null }
export const configureApi = (h) => { hooks = { ...hooks, ...h } }

let refreshing = null
async function freshSession(force = false) {
  const s = hooks.getSession()
  if (!s) return null
  const expiring = s.expires_at - Math.floor(Date.now() / 1000) < 60
  if (!force && !expiring) return s
  if (!refreshing) {
    refreshing = sb.refresh(s.refresh_token)
      .then((n) => { hooks.setSession(n); return n })
      .catch(() => { hooks.onExpired(); return null })
      .finally(() => { refreshing = null })
  }
  return refreshing
}

async function raw(path, opts, session) {
  const headers = { ...(opts.headers || {}) }
  if (opts.body && !(opts.body instanceof FormData)) headers['Content-Type'] = 'application/json'
  if (session) headers.Authorization = `Bearer ${session.access_token}`
  const bid = hooks.getBusinessId()
  if (bid) headers['X-Business-ID'] = bid
  try {
    return await fetch(`${API_URL}${path}`, { ...opts, headers, body: opts.body && !(opts.body instanceof FormData) ? JSON.stringify(opts.body) : opts.body })
  } catch {
    throw new ApiError(`Cannot reach the StockPilot API at ${API_URL}. Is the backend running and is CORS_ORIGINS set to this site's address?`, 0, 'network')
  }
}

export async function request(path, opts = {}) {
  let session = await freshSession()
  let res = await raw(path, opts, session)
  if (res.status === 401 && session) {
    session = await freshSession(true) // one silent refresh + retry before giving up
    if (!session) throw new ApiError('Your session has expired. Please sign in again.', 401, 'token_expired')
    res = await raw(path, opts, session)
    if (res.status === 401) { hooks.onExpired(); throw new ApiError('Your session has expired. Please sign in again.', 401, 'token_expired') }
  }
  if (opts.blob && res.ok) return res.blob()
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError((data && data.detail) || `Request failed (${res.status})`, res.status, data?.code)
  return data
}

const qs = (p = {}) => {
  const e = Object.entries(p).filter(([, v]) => v !== undefined && v !== null && v !== '')
  return e.length ? '?' + new URLSearchParams(e).toString() : ''
}
export const api = {
  get: (path, params) => request(path + qs(params)),
  post: (path, body) => request(path, { method: 'POST', body: body ?? {} }),
  put: (path, body) => request(path, { method: 'PUT', body }),
  del: (path) => request(path, { method: 'DELETE' }),
  upload: (path, file) => { const f = new FormData(); f.append('file', file); return request(path, { method: 'POST', body: f }) },
  blob: (path, params) => request(path + qs(params), { blob: true }),
}
export const assetUrl = (u) => (!u ? null : u.startsWith('/') ? API_URL + u : u)

export async function download(path, params, filename) {
  const blob = await api.blob(path, params)
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 2000)
}
