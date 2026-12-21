import { useEffect, useRef, useState } from 'react'
import { Bell, ChevronDown } from 'lucide-react'
import { Link, Navigate, NavLink, Outlet, useLocation } from 'react-router'
// Temporary: cropped from a screenshot. Replace with the SVG exported from Figma.
import logo from '../assets/logo-app-temp.png'
import { useStore } from '../store.jsx'
import StatusScreen from './StatusScreen.jsx'

const NAV = {
  project_manager: [
    ['Dashboard', '/dashboard'],
    ['Projects', '/projects'],
    ['Requirements', '/my-requirements'],
    ['Marketplace', '/marketplace'],
    ['Nearby Sellers', '/nearby'],
    ['Messages', '/messages'],
  ],
  seller: [
    ['Dashboard', '/dashboard'],
    ['My Products', '/products'],
    ['Requirements', '/requirements'],
    ['Orders', '/orders'],
    ['Nearby Sellers', '/nearby'],
    ['Messages', '/messages'],
  ],
}

function ProfileMenu() {
  const { account, logout } = useStore()
  const [open, setOpen] = useState(false)
  const [error, setError] = useState('')
  const ref = useRef(null)

  useEffect(() => {
    if (!open) return
    const close = (event) => {
      if (event.key === 'Escape' || (event.type === 'pointerdown' && !ref.current.contains(event.target)))
        setOpen(false)
    }
    document.addEventListener('pointerdown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('pointerdown', close)
      document.removeEventListener('keydown', close)
    }
  }, [open])

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((prev) => !prev)}
        className="flex h-[52px] items-center gap-3 rounded-full bg-app-chip pr-4 pl-1.5 text-left text-nav focus-visible:outline-2 focus-visible:outline-ink"
      >
        <span className="flex size-10 items-center justify-center rounded-full bg-ink text-sm font-bold text-white">
          {account.initials}
        </span>
        <span className="hidden leading-tight sm:block">
          <span className="block text-[15px] font-semibold">{account.name}</span>
          <span className="block text-[13px] text-ink">{account.typeLabel}</span>
        </span>
        <ChevronDown size={16} aria-hidden="true" />
        <span className="sr-only">Account menu</span>
      </button>
      {open && (
        <div className="absolute right-0 z-10 mt-2 w-64 rounded-xl border border-line bg-white p-2 shadow-lg">
          <p className="truncate px-3 py-1.5 text-xs text-muted">{account.email}</p>
          <button
            type="button"
            onClick={() => logout().catch((problem) => setError(problem.message))}
            className="block w-full rounded-lg px-3 py-2 text-left text-sm hover:bg-gray-100"
          >
            Log out
          </button>
          {error && (
            <p role="alert" className="px-3 py-1.5 text-xs text-danger-text">
              {error}
            </p>
          )}
        </div>
      )}
    </div>
  )
}

function AppHeader() {
  const { account, unread } = useStore()
  return (
    <header className="bg-app-bar px-4 py-3 sm:px-8 xl:h-[92px] xl:py-0">
      <div className="grid h-full grid-cols-[1fr_auto] items-center gap-x-4 gap-y-3 xl:grid-cols-[1fr_auto_1fr]">
        <Link to={account.home} className="flex items-center gap-2 sm:gap-3 2xl:gap-4">
          <img src={logo} alt="" className="h-9 w-auto sm:h-11 2xl:h-16" />
          <span className="text-2xl font-bold tracking-tight sm:text-3xl 2xl:text-5xl">BuildWise</span>
        </Link>
        <nav aria-label="Main" className="relative order-last col-span-2 overflow-x-auto xl:order-none xl:col-span-1">
          <ul className="flex gap-1 2xl:gap-2">
            {NAV[account.role].map(([label, to]) => (
              <li key={to}>
                <NavLink
                  to={to}
                  className={({ isActive }) =>
                    `flex h-11 items-center rounded-lg px-3.5 text-base font-semibold whitespace-nowrap text-nav 2xl:px-4 2xl:text-lg ${
                      isActive ? 'bg-white' : 'hover:bg-white/20'
                    }`
                  }
                >
                  {label}
                  {to === '/messages' && unread > 0 && (
                    <span className="ml-2 rounded-full bg-danger px-2 py-0.5 text-xs text-white">
                      {unread}
                      <span className="sr-only"> unread</span>
                    </span>
                  )}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <div className="flex items-center justify-end gap-3">
          <Link
            to="/messages"
            aria-label={unread ? `Notifications: ${unread} unread` : 'Notifications'}
            className="relative flex size-11 shrink-0 items-center justify-center rounded-full bg-app-chip text-nav"
          >
            <Bell size={20} aria-hidden="true" />
            {unread > 0 && (
              <span className="absolute top-2.5 right-2.5 size-2 rounded-full bg-danger" aria-hidden="true" />
            )}
          </Link>
          <ProfileMenu />
        </div>
      </div>
    </header>
  )
}

/** Says when a new message arrives, unless the messages page is already open. */
function NewMessageNotice() {
  const { unread } = useStore()
  const { pathname } = useLocation()
  const previous = useRef(null)
  const [shown, setShown] = useState(false)

  useEffect(() => {
    if (previous.current !== null && unread > previous.current) setShown(true)
    if (unread === 0) setShown(false)
    previous.current = unread
  }, [unread])

  useEffect(() => {
    if (!shown) return
    const timer = setTimeout(() => setShown(false), 8000)
    return () => clearTimeout(timer)
  }, [shown, unread])

  return (
    <div role="status" className="fixed right-4 bottom-4 z-20">
      {shown && !pathname.startsWith('/messages') && (
        <Link to="/messages" className="block rounded-xl bg-ink px-5 py-4 text-sm font-medium text-white shadow-lg hover:underline">
          You have a new message
        </Link>
      )}
    </div>
  )
}

/** Shell for signed-in pages. With `role`, other roles are sent to their own home page. */
export default function AppLayout({ role }) {
  const { status, account } = useStore()
  if (status !== 'ready') return <StatusScreen />
  if (!account) return <Navigate to="/login" replace />
  if (role && account.role !== role) return <Navigate to={account.home} replace />
  return (
    <div className="min-h-dvh">
      <AppHeader />
      <NewMessageNotice />
      <main className="mx-auto max-w-[1744px] px-4 py-8 sm:px-8">
        <Outlet />
      </main>
    </div>
  )
}
