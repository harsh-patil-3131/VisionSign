import {
  BookMarked,
  BookOpen,
  Camera,
  ChevronDown,
  ClipboardCheck,
  Heart,
  History,
  Home,
  Languages,
  LogOut,
  Menu,
  MessagesSquare,
  Shield,
  Trophy,
  User as UserIcon,
  X,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import ErrorBoundary from './ErrorBoundary'

const NAV = [
  { to: '/', label: 'Home', icon: Home, end: true },
  { to: '/learn', label: 'Learn', icon: BookOpen },
  { to: '/dictionary', label: 'Dictionary', icon: BookMarked },
  { to: '/text-to-sign', label: 'Text to Sign', icon: Languages },
  { to: '/translate', label: 'Sign to Text', icon: Camera },
  { to: '/communicate', label: 'Communicate', icon: MessagesSquare },
  { to: '/tests', label: 'Tests', icon: ClipboardCheck },
  { to: '/leaderboard', label: 'Leaderboard', icon: Trophy },
]

const USER_MENU = [
  { to: '/profile', label: 'Profile', icon: UserIcon },
  { to: '/favorites', label: 'Favourites', icon: Heart },
  { to: '/history', label: 'History', icon: History },
]

export function Logo() {
  return (
    <Link to="/" className="flex shrink-0 items-center gap-2" aria-label="VisionSign home">
      <span className="flex h-10 w-10 items-center justify-center rounded-xl border-b-4 border-brand-600 bg-brand-500 text-xl font-black text-white">V</span>
      <span className="text-2xl font-black text-brand-500">VisionSign</span>
    </Link>
  )
}

export default function Layout() {
  const { user, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const [menu, setMenu] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)
  const location = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    setOpen(false)
    setMenu(false)
  }, [location.pathname])

  useEffect(() => {
    if (!menu) return
    const close = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setMenu(false)
    }
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && setMenu(false)
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', esc)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', esc)
    }
  }, [menu])

  const onLogout = async () => {
    await logout()
    navigate('/login')
  }

  const userLinks = user ? [...USER_MENU, ...(user.role === 'admin' ? [{ to: '/admin', label: 'Admin', icon: Shield }] : [])] : []

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-30 border-b-2 border-line bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-[1400px] items-center justify-between gap-3 px-4">
          <Logo />
          {user && (
            <nav className="hidden items-center gap-0.5 xl:flex" aria-label="Main">
              {NAV.map(({ to, label, icon: Icon, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  className={({ isActive }) =>
                    `flex items-center gap-1.5 whitespace-nowrap rounded-xl border-2 px-2 py-2 text-[11px] font-extrabold uppercase tracking-wide transition ${
                      isActive ? 'border-brand-400 bg-brand-50 text-brand-500' : 'border-transparent text-ink-500 hover:bg-gray-100'
                    }`
                  }
                >
                  <Icon className="h-4 w-4" aria-hidden />
                  {label}
                </NavLink>
              ))}
            </nav>
          )}
          <div className="hidden items-center gap-2 xl:flex">
            {user ? (
              <div className="relative" ref={menuRef}>
                <button type="button" onClick={() => setMenu((m) => !m)} aria-expanded={menu} aria-haspopup="menu" className="flex items-center gap-2 rounded-xl border-2 border-line px-2 py-1.5 hover:bg-gray-50">
                  <span className="flex h-7 w-7 items-center justify-center rounded-full bg-brand-500 text-sm font-black text-white">{user.display_name.slice(0, 1).toUpperCase()}</span>
                  <span className="max-w-[7rem] truncate text-sm font-extrabold text-ink-700">{user.display_name}</span>
                  <ChevronDown className="h-4 w-4 text-ink-500" />
                </button>
                {menu && (
                  <div role="menu" className="absolute right-0 mt-2 w-52 overflow-hidden rounded-2xl border-2 border-line bg-white py-1 shadow-lg">
                    {userLinks.map(({ to, label, icon: Icon }) => (
                      <Link key={to} to={to} role="menuitem" className="flex items-center gap-3 px-4 py-2.5 text-sm font-extrabold text-ink-700 hover:bg-gray-50">
                        <Icon className="h-4 w-4" /> {label}
                      </Link>
                    ))}
                    <button type="button" role="menuitem" onClick={onLogout} className="flex w-full items-center gap-3 border-t-2 border-line px-4 py-2.5 text-sm font-extrabold text-red-600 hover:bg-red-50">
                      <LogOut className="h-4 w-4" /> Log out
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <>
                <Link to="/login" className="btn btn-ghost !py-2 text-xs">
                  Log in
                </Link>
                <Link to="/register" className="btn btn-primary !py-2 text-xs">
                  Sign up
                </Link>
              </>
            )}
          </div>
          <button type="button" className="rounded-xl p-2 text-ink-700 hover:bg-gray-100 xl:hidden" aria-label={open ? 'Close menu' : 'Open menu'} aria-expanded={open} onClick={() => setOpen((o) => !o)}>
            {open ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
          </button>
        </div>
        {open && (
          <div className="max-h-[calc(100vh-4rem)] overflow-y-auto border-t-2 border-line bg-white px-4 py-3 xl:hidden">
            {user && (
              <nav className="grid gap-1 sm:grid-cols-2" aria-label="Mobile">
                {[...NAV, ...userLinks].map(({ to, label, icon: Icon, ...rest }) => (
                  <NavLink key={to} to={to} end={'end' in rest ? Boolean(rest.end) : false} className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-3 font-extrabold uppercase tracking-wider ${isActive ? 'bg-brand-50 text-brand-500' : 'text-ink-700'}`}>
                    <Icon className="h-5 w-5" /> {label}
                  </NavLink>
                ))}
              </nav>
            )}
            <div className="mt-3 flex gap-2">
              {user ? (
                <button type="button" onClick={onLogout} className="btn btn-ghost w-full">
                  <LogOut className="h-4 w-4" /> Log out
                </button>
              ) : (
                <>
                  <Link to="/login" className="btn btn-ghost flex-1">
                    Log in
                  </Link>
                  <Link to="/register" className="btn btn-primary flex-1">
                    Sign up
                  </Link>
                </>
              )}
            </div>
          </div>
        )}
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">
        <ErrorBoundary resetKey={location.pathname}>
          <Outlet />
        </ErrorBoundary>
      </main>
      <footer className="border-t-2 border-line bg-white py-5 text-center text-xs font-semibold text-ink-500">
        VisionSign is an educational tool and not a substitute for a qualified sign language interpreter.
      </footer>
    </div>
  )
}
