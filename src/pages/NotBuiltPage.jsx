import { Button, Card } from '../components/ui.jsx'
import { useStore } from '../store.jsx'

/** Shown for links in the design that lead to screens not designed yet. */
export default function NotBuiltPage() {
  const { account } = useStore()
  return (
    <Card className="flex flex-col items-center px-6 py-20 text-center">
      <h1 className="text-2xl font-bold">This page isn't built yet</h1>
      <p className="mt-2 mb-6 text-muted">There is no design for this screen yet.</p>
      <Button to={account.home}>Go back</Button>
    </Card>
  )
}
