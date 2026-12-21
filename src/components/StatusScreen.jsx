import { useStore } from '../store.jsx'
import { Button } from './ui.jsx'

/** Shown while the first data loads, or when the server cannot be reached. */
export default function StatusScreen() {
  const { status, message, retry } = useStore()
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-4 p-6 text-center">
      {status === 'error' ? (
        <>
          <p role="alert">{message}</p>
          <Button onClick={retry}>Try again</Button>
        </>
      ) : (
        <p role="status" className="text-muted">
          Loading…
        </p>
      )}
    </main>
  )
}
