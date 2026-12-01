import { lazy, Suspense } from 'react'
import { Link, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { GuestRoute, ProtectedRoute } from './components/RouteGuards'
import { PageLoader } from './components/ui'
import { ForgotPasswordPage, LoginPage, RegisterPage, ResetPasswordPage, VerifyEmailPage } from './pages/AuthPages'
import HomePage from './pages/HomePage'

// Route-level code splitting: each page is downloaded only when it is first opened.
const LearnPage = lazy(() => import('./pages/LearnPage'))
const LessonPage = lazy(() => import('./pages/LessonPage'))
const TranslatePage = lazy(() => import('./pages/TranslatePage'))
const TextToSignPage = lazy(() => import('./pages/TextToSignPage'))
const CommunicationPage = lazy(() => import('./pages/CommunicationPage'))
const LeaderboardPage = lazy(() => import('./pages/LeaderboardPage'))
const ProfilePage = lazy(() => import('./pages/ProfilePage'))
const DictionaryPage = lazy(() => import('./pages/DictionaryPages').then((m) => ({ default: m.DictionaryPage })))
const SignDetailPage = lazy(() => import('./pages/DictionaryPages').then((m) => ({ default: m.SignDetailPage })))
const FavoritesPage = lazy(() => import('./pages/CommunicationHistoryPages').then((m) => ({ default: m.FavoritesPage })))
const HistoryPage = lazy(() => import('./pages/CommunicationHistoryPages').then((m) => ({ default: m.HistoryPage })))
const TestsPage = lazy(() => import('./pages/TestPages').then((m) => ({ default: m.TestsPage })))
const TestRunPage = lazy(() => import('./pages/TestPages').then((m) => ({ default: m.TestRunPage })))
const admin = () => import('./pages/admin/AdminPages')
const AdminRoute = lazy(() => admin().then((m) => ({ default: m.AdminRoute })))
const AdminLayout = lazy(() => admin().then((m) => ({ default: m.AdminLayout })))
const AdminDashboard = lazy(() => admin().then((m) => ({ default: m.AdminDashboard })))
const AdminVocabulary = lazy(() => admin().then((m) => ({ default: m.AdminVocabulary })))
const AdminSignEdit = lazy(() => admin().then((m) => ({ default: m.AdminSignEdit })))
const AdminImport = lazy(() => admin().then((m) => ({ default: m.AdminImport })))
const AdminUsers = lazy(() => admin().then((m) => ({ default: m.AdminUsers })))
const AdminDataset = lazy(() => import('./pages/admin/AdminDataset'))

function NotFound() {
  return (
    <div className="card mx-auto max-w-md p-8 text-center">
      <p className="text-6xl font-black text-brand-500">404</p>
      <p className="mt-2 font-bold text-ink-500">This page does not exist.</p>
      <Link to="/" className="btn btn-primary mt-6">
        Go home
      </Link>
    </div>
  )
}

export default function App() {
  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route element={<Layout />}>
          {/* Guest + learner: landing page or dashboard */}
          <Route index element={<HomePage />} />
          <Route path="verify-email" element={<VerifyEmailPage />} />
          <Route path="reset-password" element={<ResetPasswordPage />} />

          <Route element={<GuestRoute />}>
            <Route path="login" element={<LoginPage />} />
            <Route path="register" element={<RegisterPage />} />
            <Route path="forgot-password" element={<ForgotPasswordPage />} />
          </Route>

          {/* Learner (and admin) */}
          <Route element={<ProtectedRoute />}>
            <Route path="learn" element={<LearnPage />} />
            <Route path="lessons/:id" element={<LessonPage />} />
            <Route path="translate" element={<TranslatePage />} />
            <Route path="text-to-sign" element={<TextToSignPage />} />
            <Route path="communicate" element={<CommunicationPage />} />
            <Route path="dictionary" element={<DictionaryPage />} />
            <Route path="dictionary/category/:slug" element={<DictionaryPage />} />
            <Route path="dictionary/:id" element={<SignDetailPage />} />
            <Route path="favorites" element={<FavoritesPage />} />
            <Route path="history" element={<HistoryPage />} />
            <Route path="tests" element={<TestsPage />} />
            <Route path="tests/:id" element={<TestRunPage />} />
            <Route path="leaderboard" element={<LeaderboardPage />} />
            <Route path="profile" element={<ProfilePage />} />

            {/* Admin only */}
            <Route path="admin" element={<AdminRoute />}>
              <Route element={<AdminLayout />}>
                <Route index element={<AdminDashboard />} />
                <Route path="vocabulary" element={<AdminVocabulary />} />
                <Route path="vocabulary/:id" element={<AdminSignEdit />} />
                <Route path="import" element={<AdminImport />} />
                <Route path="users" element={<AdminUsers />} />
                <Route path="dataset" element={<AdminDataset />} />
              </Route>
            </Route>
          </Route>
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  )
}
