import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import './App.css'
import AdminPage from './pages/AdminPage'
import ChatPage from './pages/ChatPage'

function AppNavigation() {
  const location = useLocation()
  const isChat = location.pathname.startsWith('/chat')
  const isAdmin = location.pathname.startsWith('/admin')

  return (
    <header className="unified-nav">
      <Link className={isChat ? 'nav-link active' : 'nav-link'} to="/chat">
        Chat
      </Link>
      <Link className={isAdmin ? 'nav-link active' : 'nav-link'} to="/admin">
        Admin
      </Link>
    </header>
  )
}

function App() {
  return (
    <BrowserRouter>
      <div className="unified-shell">
        <AppNavigation />
        <Routes>
          <Route path="/" element={<Navigate to="/chat" replace />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/admin" element={<AdminPage protectedView />} />
          <Route path="/admin/login" element={<AdminPage />} />
          <Route path="*" element={<Navigate to="/chat" replace />} />
        </Routes>
      </div>
    </BrowserRouter>
  )
}

export default App
