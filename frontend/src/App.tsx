import React, { lazy, Suspense } from 'react'
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './contexts/AuthContext'
import { Layout } from './components/Layout'
import Landing from './components/Landing'
import './index.css'

const Auth = lazy(() => import('auth/Auth'))
const Dashboard = lazy(() => import('dashboard/Dashboard'))
const Editor = lazy(() => import('editor/Editor'))
const Chat = lazy(() => import('chat/Chat'))
const SidebarComp = lazy(() => import('sidebar/Sidebar'))
const Preview = lazy(() => import('preview/Preview'))
const Templates = lazy(() => import('dashboard/Templates'))
const Settings = lazy(() => import('dashboard/Settings'))
const Help = lazy(() => import('dashboard/Help'))
const Share = lazy(() => import('dashboard/Share'))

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
          <Route path="/login" element={<Auth />} />
          <Route path="/app" element={
            <Layout>
              <Suspense fallback={<div className="flex items-center justify-center h-screen bg-background">Loading microfrontends...</div>}>
                <Routes>
                  <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
                  <Route path="/projects/:id" element={<ProtectedRoute><Editor /></ProtectedRoute>} />
                  <Route path="/chat" element={<ProtectedRoute><Chat /></ProtectedRoute>} />
                  <Route path="/preview" element={<ProtectedRoute><Preview /></ProtectedRoute>} />
                  <Route path="/templates" element={<ProtectedRoute><Templates /></ProtectedRoute>} />
                  <Route path="/settings" element={<ProtectedRoute><Settings /></ProtectedRoute>} />
                  <Route path="/help" element={<ProtectedRoute><Help /></ProtectedRoute>} />
                  <Route path="/share" element={<ProtectedRoute><Share /></ProtectedRoute>} />
                  <Route path="/app/*" element={<Layout><Suspense fallback={<div className="flex items-center justify-center h-screen bg-background">Loading microfrontends...</div>}><Routes><Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} /><Route path="/projects/:id" element={<ProtectedRoute><Editor /></ProtectedRoute>} /><Route path="/chat" element={<ProtectedRoute><Chat /></ProtectedRoute>} /><Route path="/preview" element={<ProtectedRoute><Preview /></ProtectedRoute>} /><Route path="/templates" element={<ProtectedRoute><Templates /></ProtectedRoute>} /><Route path="/settings" element={<ProtectedRoute><Settings /></ProtectedRoute>} /><Route path="/help" element={<ProtectedRoute><Help /></ProtectedRoute>} /><Route path="/share" element={<ProtectedRoute><Share /></ProtectedRoute>} /><Route index element={<Navigate to="/dashboard" />} /></Routes></Suspense></Layout>} />
                </Routes>
              </Suspense>
            </Layout>
          } />
        </Routes>
      </AuthProvider>
    </Router>
  )
}

export default AppContent
