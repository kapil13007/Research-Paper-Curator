import { createContext, useContext, useState, useEffect } from 'react'
import { refreshToken } from '../api.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [token, setToken] = useState(null)
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    // Try to refresh token on mount (handles page reload)
    refreshToken()
      .then(data => {
        setToken(data.access_token)
        setUser({ id: data.user_id, email: data.email })
      })
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  const signIn = (data) => {
    setToken(data.access_token)
    setUser({ id: data.user_id, email: data.email })
  }

  const signOut = () => {
    setToken(null)
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ token, user, loading, signIn, signOut }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
