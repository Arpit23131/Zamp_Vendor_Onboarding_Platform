import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import AdminLayout from './layouts/AdminLayout'
import PublicLayout from './layouts/PublicLayout'
import { useAuth } from './context/AuthContext'
import { PageLoader } from './components/ui'

import Landing from './pages/Landing'
import Register from './pages/Register'
import RegisterSuccess from './pages/RegisterSuccess'
import Track from './pages/Track'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Vendors from './pages/Vendors'
import VendorDetail from './pages/VendorDetail'
import Submissions from './pages/Submissions'
import SubmissionDetail from './pages/SubmissionDetail'
import Processing from './pages/Processing'
import Validations from './pages/Validations'
import Reviews from './pages/Reviews'
import AuditLogs from './pages/AuditLogs'
import Notifications from './pages/Notifications'
import Users from './pages/Users'
import Settings from './pages/Settings'
import ValidationRules from './pages/ValidationRules'
import NotificationSettings from './pages/NotificationSettings'
import NotFound from './pages/NotFound'

function ProtectedRoute({ children, adminOnly = false }) {
  const { user, loading, isAdmin } = useAuth()
  const location = useLocation()

  if (loading) return <PageLoader label="Checking your session…" />
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (adminOnly && !isAdmin) return <Navigate to="/app" replace />
  return children
}

export default function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route path="/" element={<Landing />} />
        <Route path="/register" element={<Register />} />
        <Route path="/register/success" element={<RegisterSuccess />} />
        <Route path="/track" element={<Track />} />
        <Route path="/track/:applicationId" element={<Track />} />
        <Route path="/login" element={<Login />} />
      </Route>

      <Route
        path="/app"
        element={
          <ProtectedRoute>
            <AdminLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Dashboard />} />
        <Route path="vendors" element={<Vendors />} />
        <Route path="vendors/:vendorId" element={<VendorDetail />} />
        <Route path="submissions" element={<Submissions />} />
        <Route path="submissions/:submissionId" element={<SubmissionDetail />} />
        <Route path="submissions/:submissionId/:tab" element={<SubmissionDetail />} />
        <Route path="processing" element={<Processing />} />
        <Route path="validations" element={<Validations />} />
        <Route path="reviews" element={<Reviews />} />
        <Route path="audit" element={<AuditLogs />} />
        <Route path="notifications" element={<Notifications />} />
        <Route path="users" element={<ProtectedRoute adminOnly><Users /></ProtectedRoute>} />
        <Route path="settings" element={<Settings />} />
        <Route path="settings/validation-rules" element={<ValidationRules />} />
        <Route path="settings/notifications" element={<NotificationSettings />} />
      </Route>

      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}
