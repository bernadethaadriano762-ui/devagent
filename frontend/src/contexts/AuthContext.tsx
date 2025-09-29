import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react'
import { authUtils } from '../services/authApi' // Assume this exists

interface AuthContextType {
  token: string | null
  isLoggedIn: boolean
  login: (token: string) => void
  logout: () => void
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export const useAuth = () => {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}

interface AuthProviderProps {
  children: ReactNode
}

export const AuthProvider: React.FC<AuthProviderProps> = ({ children }) => {
  const [token, setToken] = useState<string | null>(localStorage.getItem('token'))
  const [isLoggedIn, setIsLoggedIn] = useState<boolean>(!!token)

  useEffect(() => {
    const currentToken = localStorage.getItem('token')
    setToken(currentToken)
    setIsLoggedIn(!!currentToken)
  }, [])

  const login = (newToken: string) => {
    localStorage.setItem('token', newToken)
    authUtils.setToken(newToken) // If utils handle more
    setToken(newToken)
    setIsLoggedIn(true)
  }

  const logout = () => {
    localStorage.removeItem('token')
    authUtils.removeToken()
    setToken(null)
    setIsLoggedIn(false)
  }

  const value: AuthContextType = {
    token,
    isLoggedIn,
    login,
    logout,
  }

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}
