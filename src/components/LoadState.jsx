import { Button, Card } from './ui.jsx'

/** Shown in place of a page's content until its data arrives. */
export default function LoadState({ error, retry }) {
  return (
    <Card className="flex flex-col items-center gap-4 px-6 py-16 text-center">
      {error ? (
        <>
          <p role="alert">{error}</p>
          <Button variant="secondary" onClick={retry}>
            Try again
          </Button>
        </>
      ) : (
        <p role="status" className="text-muted">
          Loading…
        </p>
      )}
    </Card>
  )
}
