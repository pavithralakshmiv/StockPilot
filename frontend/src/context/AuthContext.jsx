
import { createContext, useContext, useEffect, useRef, useState } from 'react'
import { api, supabase } from '../services/api'

const Ctx = createContext(null)
export const useAuth = () => useContext(Ctx)

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null)
  const [business, setBusiness] = useState(null)
  const [loading, setLoading] = useState(true)
  const loadId = useRef(0)

  async function loadBusiness() {
    const currentLoad = ++loadId.current

    try {
      const me = await api('/me')
      const b = me.businesses?.[0] || null

      if (currentLoad !== loadId.current) return

      if (b) {
        localStorage.setItem('businessId', String(b.id))
      } else {
        localStorage.removeItem('businessId')
      }

      setBusiness(b)
    } catch (error) {
      if (currentLoad === loadId.current) {
        localStorage.removeItem('businessId')
        setBusiness(null)
      }
      throw error
    }
  }

  useEffect(() => {
    let active = true

    async function initialize() {
      try {
        const { data, error } = await supabase.auth.getSession()
        if (error) throw error

        if (!active) return

        setSession(data.session)

        if (data.session) {
          await loadBusiness()
        } else {
          setBusiness(null)
          localStorage.removeItem('businessId')
        }
      } catch (error) {
        console.error('Authentication initialization failed:', error)
      } finally {
        if (active) setLoading(false)
      }
    }

    initialize()

    const { data: sub } = supabase.auth.onAuthStateChange((_event, newSession) => {
      if (!active) return

      setSession(newSession)
      setLoading(true)

      Promise.resolve().then(async () => {
        try {
          if (newSession) {
            await loadBusiness()
          } else {
            ++loadId.current
            setBusiness(null)
            localStorage.removeItem('businessId')
          }
        } catch (error) {
          console.error('Business loading failed:', error)
        } finally {
          if (active) setLoading(false)
        }
      })
    })

    return () => {
      active = false
      sub.subscription.unsubscribe()
    }
  }, [])

  async function register({ email, password, businessName, ownerName, businessType }) {
    setLoading(true)

    try {
      const { data, error } = await supabase.auth.signUp({ email, password })
      if (error) throw error

      if (!data.session) {
        throw new Error('Signup did not create a session. Check email confirmation settings.')
      }

      setSession(data.session)

      await api('/businesses', {
        method: 'POST',
        body: {
          name: businessName,
          owner_name: ownerName,
          business_type: businessType
        }
      })

      await loadBusiness()
    } finally {
      setLoading(false)
    }
  }

  async function login(email, password) {
    setLoading(true)

    try {
      const { data, error } = await supabase.auth.signInWithPassword({
        email,
        password
      })

      if (error) throw error

      setSession(data.session)
      await loadBusiness()
    } finally {
      setLoading(false)
    }
  }

  async function logout() {
    setLoading(true)

    try {
      await supabase.auth.signOut()
      ++loadId.current
      setSession(null)
      setBusiness(null)
      localStorage.removeItem('businessId')
    } finally {
      setLoading(false)
    }
  }

  const value = {
    session,
    business,
    loading,
    register,
    login,
    logout,
    role: business?.role
  }

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
