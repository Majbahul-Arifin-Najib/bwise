import { useState } from 'react'
import { Calendar, MapPin, MessageSquare, Navigation, Pencil, Send } from 'lucide-react'
import LoadState from '../components/LoadState.jsx'
import MessageDialog from '../components/MessageDialog.jsx'
import { FilterSelect } from '../components/fields.jsx'
import { Button, Card, PageHeader, Pill } from '../components/ui.jsx'
import { formatDate } from '../lib/dates.js'
import { formatNumber } from '../lib/numbers.js'
import { offerStatus } from '../lib/offers.js'
import { useLoad } from '../lib/useLoad.js'

// Filtering and viewing requirements is feature 1.3. Sending offers is feature 3.4.
const ALL_AREAS = 'All areas'
const SORTS = {
  'Newest first': (a, b) => b.publishedAt.localeCompare(a.publishedAt),
  'Nearest first': (a, b) => (a.distance?.km ?? Infinity) - (b.distance?.km ?? Infinity),
  'Needed soonest': (a, b) => (a.neededBy ?? '9999').localeCompare(b.neededBy ?? '9999'),
}
export default function RequirementsPage() {
  const { data, error, retry } = useLoad('/requirements')
  const [replying, setReplying] = useState(null)
  // Member-3 (1.3): filter by delivery area and sort by distance or date.
  const [area, setArea] = useState(ALL_AREAS)
  const [sort, setSort] = useState('Newest first')
  const areas = [ALL_AREAS, ...new Set((data ?? []).map((r) => r.area))].sort((a, b) =>
    a === ALL_AREAS ? -1 : b === ALL_AREAS ? 1 : a.localeCompare(b),
  )
  const shown = (data ?? []).filter((r) => area === ALL_AREAS || r.area === area).sort(SORTS[sort])

  return (
    <>
      <PageHeader
        title="Open requirements"
        subtitle="Materials that project managers need and you can supply. Send a price offer or ask a question."
        actions={
          <Button variant="secondary" to="/orders">
            Your Orders & Offers
          </Button>
        }
      />
      {!data && <LoadState error={error} retry={retry} />}
      {data && !data.length && (
        <Card className="px-6 py-16 text-center text-muted">There are no open requirements for you right now.</Card>
      )}
      {data?.length > 0 && (
        <Card className="mb-6 grid gap-3 p-4 sm:grid-cols-2 sm:px-6">
          <FilterSelect label="Delivery area" value={area} options={areas} onChange={setArea} />
          <FilterSelect label="Sort by" value={sort} options={Object.keys(SORTS)} onChange={setSort} />
        </Card>
      )}
      {data?.length > 0 && !shown.length && (
        <Card className="px-6 py-10 text-center text-muted">No open requirements in {area}.</Card>
      )}
      <div className="grid gap-6 lg:grid-cols-2">
        {shown.map((requirement) => (
          <Card key={requirement.id} className="flex flex-col p-6">
            <h2 className="text-lg font-semibold break-words">{requirement.title}</h2>
            <p className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
              <span>{requirement.manager}</span>
              <span className="inline-flex items-center gap-1">
                <MapPin size={14} aria-hidden="true" /> {requirement.area}
              </span>
              <span>Published {formatDate(requirement.publishedAt)}</span>
              {requirement.neededBy && (
                <span className="inline-flex items-center gap-1">
                  <Calendar size={14} aria-hidden="true" /> Needed by {formatDate(requirement.neededBy)}
                </span>
              )}
              {requirement.distance && (
                <span className="inline-flex items-center gap-1">
                  <Navigation size={14} aria-hidden="true" /> {requirement.distance.km} km from your shop
                  {requirement.distance.approximate && ' (approx.)'}
                </span>
              )}
            </p>
            {requirement.description && <p className="mt-3 text-sm break-words">{requirement.description}</p>}
            <ul className="mt-4 mb-5 divide-y divide-line rounded-lg border border-line text-sm">
              {requirement.items.map((item, index) => (
                <li key={index} className="flex justify-between gap-4 px-4 py-2.5">
                  <span className="min-w-0 break-words">{item.name}</span>
                  <span className="font-medium whitespace-nowrap">
                    {formatNumber(item.quantity)} {item.unit}
                  </span>
                </li>
              ))}
            </ul>
            <div className="mt-auto flex flex-wrap items-center gap-3">
              {requirement.myOffer && ['pending', 'countered'].includes(requirement.myOffer.status) ? (
                <Button icon={Pencil} to={`/requirements/${requirement.id}/offer`}>
                  Revise Offer
                  <span className="sr-only"> for {requirement.title}</span>
                </Button>
              ) : (
                <Button icon={Send} to={`/requirements/${requirement.id}/offer`}>
                  {requirement.myOffer && requirement.myOffer.status !== 'accepted' ? 'Send New Offer' : 'Send Offer'}
                  <span className="sr-only"> for {requirement.title}</span>
                </Button>
              )}
              <Button variant="secondary" icon={MessageSquare} onClick={() => setReplying(requirement)}>
                Message manager
                <span className="sr-only"> about {requirement.title}</span>
              </Button>
              {requirement.myOffer && (
                <span className="text-sm">
                  Your offer: <Pill {...offerStatus(requirement.myOffer, 'seller')} />
                </span>
              )}
            </div>
          </Card>
        ))}
      </div>
      <MessageDialog
        target={replying && { requirementId: replying.id }}
        name={replying?.manager}
        about={`About ${replying?.title}.`}
        onClose={() => setReplying(null)}
      />
    </>
  )
}
