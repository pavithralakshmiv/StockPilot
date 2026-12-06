import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import * as sb from '../lib/supabase'
import { api, configureApi } from '../lib/api'

const Ctx = createContext(null)
export const useAuth = () => useContext(Ctx)
const BIZ_KEY = 'stockpilot.business'
const PENDING_KEY = 'stockpilot.pending_business'

export function AuthProvider({ children }) {
  const [session, setSessionState] = useState(() => sb.loadSession())
  const [me, setMe] = useState(null)
  const [business, setBusiness] = useState(null)
  const [businessId, setBusinessId] = useState(() => localStorage.getItem(BIZ_KEY))
  const [loading, setLoading] = useState(Boolean(sb.loadSession()))
  const [expired, setExpired] = useState(false)
  const sessionRef = useRef(session)
  const bizRef = useRef(businessId)

  const setSession = useCallback((s) => { sessionRef.current = s; sb.saveSession(s); setSessionState(s) }, [])
  const clear = useCallback(() => {
    setSession(null); setMe(null); setBusiness(null)
  }, [setSession])

  useEffect(() => { bizRef.current = businessId }, [businessId])
  useEffect(() => {
    configureApi({
      getSession: () => sessionRef.current,
      setSession,
      getBusinessId: () => bizRef.current,
      onExpired: () => { clear(); setExpired(true) },
    })
  }, [setSession, clear])

  const loadMe = useCallback(async () => {
    const data = await api.get('/api/me')
    // finish a registration that was waiting for email confirmation
    const pending = localStorage.getItem(PENDING_KEY)
    if (pending && data.memberships.length === 0) {
      try {
        const m = await api.post('/api/business', JSON.parse(pending))
        data.memberships = [m]
      } catch { /* user can create it from the onboarding screen */ }
      localStorage.removeItem(PENDING_KEY)
    }
    setMe(data)
    const ids = data.memberships.map((m) => m.business_id)
    let active = bizRef.current && ids.includes(bizRef.current) ? bizRef.current : ids[0] || null
    bizRef.current = active
    setBusinessId(active)
    if (active) localStorage.setItem(BIZ_KEY, active); else localStorage.removeItem(BIZ_KEY)
    setBusiness(active ? await api.get('/api/business') : null)
    return data
  }, [])

  useEffect(() => {
    if (!sessionRef.current) { setLoading(false); return }
    loadMe().catch(() => {}).finally(() => setLoading(false))
  }, [loadMe])

  const login = async (email, password) => {
    const s = await sb.signIn(email, password)
    setSession(s); setExpired(false); setLoading(true)
    try { await loadMe() } finally { setLoading(false) }
  }

  const register = async ({ email, password, ...biz }) => {
    const res = await sb.signUp(email, password, { full_name: biz.owner_name })
    const s = sb.toSession(res)
    if (!s) { // email confirmation required
      localStorage.setItem(PENDING_KEY, JSON.stringify(biz))
      return { needsConfirmation: true }
    }
    setSession(s); setExpired(false); setLoading(true)
    try { await api.post('/api/business', biz); await loadMe() } finally { setLoading(false) }
    return { needsConfirmation: false }
  }

  const logout = async () => {
    const t = sessionRef.current?.access_token
    clear(); localStorage.removeItem(BIZ_KEY)
    if (t) sb.signOutRemote(t)
  }

  const switchBusiness = async (id) => {
    bizRef.current = id; setBusinessId(id); localStorage.setItem(BIZ_KEY, id)
    setBusiness(await api.get('/api/business'))
  }

  const membership = me?.memberships.find((m) => m.business_id === businessId)
  const value = useMemo(() => ({
    session, me, business, businessId, loading, expired, login, register, logout, loadMe, switchBusiness,
    refreshBusiness: async () => setBusiness(await api.get('/api/business')),
    role: membership?.role, isAdmin: membership?.role === 'admin',
    can: (p) => membership?.role === 'admin' || (membership?.permissions || []).includes(p),
    // eslint-disable-next-line
  }), [session, me, business, businessId, loading, expired, membership])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
