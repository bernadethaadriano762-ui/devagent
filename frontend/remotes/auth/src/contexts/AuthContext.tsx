import { createContext, useContext, useState } from 'react'
import { ReactNode } from 'react'

interface AuthContextType {
  token: string | null
  isLoggedIn: boolean
  login: (token: string) => void
  logout: () => void
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export const useAuth = () => {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}

export const AuthProvider = ({ children }: { children: ReactNode }) => {
  const [token, setToken] = useState<string | null>(null)
  const login = (t: string) => setToken(t)
  const logout = () => setToken(null)
  return (
    <AuthContext.Provider value={{ token, isLoggedIn: !!token, login, logout }}>{children}</AuthContext.Provider>
  )
}
