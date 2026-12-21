import { Navigate } from 'react-router'
import { useStore } from '../store.jsx'
import Header from './Header.jsx'
import StatusScreen from './StatusScreen.jsx'

/** Shell for the login and register pages. Signed-in users go straight to their home page. */
export default function PublicPage({ title, children }) {
  const { status, account } = useStore()
  if (status !== 'ready') return <StatusScreen />
  if (account) return <Navigate to={account.home} replace />
  return (
    <div className="flex min-h-dvh flex-col">
      <Header />
      <main className="flex flex-1 items-center justify-center px-4 py-10">
        <section className="w-full max-w-md rounded-2xl border border-line bg-white p-6 shadow-sm sm:p-8">
          <h1 className="mb-6 text-2xl font-bold">{title}</h1>
          {children}
        </section>
      </main>
    </div>
  )
}
