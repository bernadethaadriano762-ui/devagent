import React, { lazy, Suspense } from 'react'
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './contexts/AuthContext'
import { Layout } from './components/Layout'
import Landing from './components/Landing'
import DevInterface from './components/DevInterface'
import './index.css'

const Auth = lazy(() => import('auth/Auth').catch(() => ({ default: () => <div>Auth component not available</div> })))

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isLoggedIn } = useAuth()
  return isLoggedIn ? <>{children}</> : <Navigate to="/login" />
}

function AppContent() {
  return (
    <Router>
      <AuthProvider>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={
            <Suspense fallback={<div className="flex items-center justify-center h-screen">Loading...</div>}>
              <Auth />
            </Suspense>
          } />
          <Route path="/app" element={
            <ProtectedRoute>
              <DevInterface />
            </ProtectedRoute>
          } />
          <Route path="/dev" element={<DevInterface />} />
        </Routes>
      </AuthProvider>
    </Router>
  )
}

export default AppContent
