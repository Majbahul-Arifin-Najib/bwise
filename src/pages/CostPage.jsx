import { useState } from 'react'
import { Calculator, CircleCheck, FileSpreadsheet, Link2, Scale, Sparkles, TriangleAlert, Wallet } from 'lucide-react'
import { Navigate, useLocation, useParams } from 'react-router'
import { FilterSelect, FormError } from '../components/fields.jsx'
import LoadState from '../components/LoadState.jsx'
import MatchDialog from '../components/MatchDialog.jsx'
import { Button, Card, PageHeader, StatCard, TableHead } from '../components/ui.jsx'
import { plural } from '../lib/dates.js'
import { formatBDT, formatNumber } from '../lib/numbers.js'
import { useLoad } from '../lib/useLoad.js'
import { useStore } from '../store.jsx'

const FLAGS = {
  none: { label: 'No match', tone: 'bg-red-100 text-red-700', text: 'No matching product is available.' },
  unit: { label: 'Different unit', tone: 'bg-amber-100 text-yellow-800', text: 'Similar products use another unit.' },
  matched: { label: 'Matched', tone: 'bg-green-100 text-green-800' },
  manual: { label: 'Matched by you', tone: 'bg-blue-100 text-blue-700' },
}

const range = (low, high) => (low === high ? formatBDT(low) : `${formatBDT(low)} – ${formatBDT(high)}`)

function StatusCell({ item }) {
  const { label, tone, text } = FLAGS[item.status]
  const note =
    item.status === 'matched'
      ? plural(item.productCount, 'product')
      : item.status === 'manual'
        ? `${item.low.name}${item.low.stock === 'Out of stock' ? ' (out of stock)' : ''}`
        : text
  return (
    <>
      <span className={`inline-block rounded-full px-2.5 py-1 text-[13px] leading-none font-medium whitespace-nowrap ${tone}`}>
        {label}
      </span>
      <p className="mt-1.5 text-[13px] text-muted">{note}</p>
    </>
  )
}

function ItemRow({ item, canEdit, onMatch, onClear }) {
  const cell = 'px-6 py-4 align-top'
  const isPriced = Boolean(item.low)
  return (
    <tr className="border-b border-line">
      <td className={`${cell} text-[15px] font-semibold`}>{item.name}</td>
      <td className={`${cell} whitespace-nowrap`}>
        {formatNumber(item.quantity)} {item.unit}
      </td>
      <td className={`${cell} whitespace-nowrap`}>
        {isPriced ? (
          <>
            <p>{range(item.low.price, item.high.price)}</p>
            <p className="text-[13px] text-muted">per {item.low.unit.toLowerCase()}</p>
          </>
        ) : (
          '—'
        )}
      </td>
      <td className={`${cell} font-semibold whitespace-nowrap`}>
        {isPriced ? range(item.low.total, item.high.total) : '—'}
      </td>
      <td className={cell}>
        <StatusCell item={item} />
      </td>
      {canEdit && (
        <td className={cell}>
          <div className="flex justify-end gap-2">
            {item.status === 'manual' && (
              <Button variant="secondary" onClick={onClear}>
                Undo
                <span className="sr-only"> match for {item.name}</span>
              </Button>
            )}
            <Button variant="secondary" icon={Link2} onClick={onMatch}>
              {isPriced ? 'Change' : 'Match'}
              <span className="sr-only"> {item.name}</span>
            </Button>
          </div>
        </td>
      )}
    </tr>
  )
}

/** How the planned budget compares with the expected range. */
function compare(budget, { low, high }) {
  if (budget >= high) return { value: formatBDT(budget - high), note: 'Budget left at the highest prices' }
  if (budget < low) return { value: formatBDT(low - budget), note: 'Over budget even at the lowest prices' }
  return { value: formatBDT(high - budget), note: 'Over budget at the highest prices' }
}

export default function CostPage() {
  const { id } = useParams()
  const { projects, request } = useStore()
  const imported = useLocation().state?.imported
  const [estimationId, setEstimationId] = useState(null)
  const [matching, setMatching] = useState(null)
  const [actionError, setActionError] = useState('')
  const base = `/projects/${encodeURIComponent(id)}/cost`
  const { data, error, retry, setData } = useLoad(estimationId ? `${base}?estimation=${estimationId}` : base)
  const listings = useLoad('/marketplace')

  const project = projects.find((p) => p.id === id)
  if (!project) return <Navigate to="/projects" replace />
  const canEdit = project.status !== 'Closed'

  const change = async (...args) => {
    setData(await request(...args))
    setActionError('')
  }
  const clear = (item) =>
    change('DELETE', `${base}/items/${item.id}/match`).catch((problem) => setActionError(problem.message))

  const header = (actions) => (
    <PageHeader
      crumbs={[
        { label: 'Projects', to: '/projects' },
        { label: project.name, to: `/projects/${id}` },
        { label: 'Expected cost' },
      ]}
      title="Expected cost"
      subtitle="Your estimation priced with products listed in the marketplace."
      actions={actions}
    />
  )
  if (!data)
    return (
      <>
        {header()}
        <LoadState error={error} retry={retry} />
      </>
    )
  if (!data.estimations.length)
    return (
      <>
        {header()}
        <Card className="flex flex-col items-center px-6 py-16 text-center">
          <FileSpreadsheet size={44} className="text-muted" aria-hidden="true" />
          <h2 className="mt-5 text-xl font-bold">This project has no estimation yet</h2>
          <p className="mt-2 mb-6 max-w-lg text-muted">
            The expected cost appears here once you save a material estimation.
          </p>
          {canEdit && (
            <Button to={`/projects/${id}/import`} icon={FileSpreadsheet}>
              Import Estimation
            </Button>
          )}
        </Card>
      </>
    )

  const titles = new Map(data.estimations.map((e) => [`${e.title} (#${e.id})`, e.id]))
  const selectedTitle = [...titles].find(([, value]) => value === data.estimationId)[0]
  const budget = compare(project.budget, data)
  const pricedCount = data.items.length - data.flagged

  return (
    <>
      {header(
        <>
          {titles.size > 1 && (
            <FilterSelect
              label="Estimation"
              value={selectedTitle}
              options={[...titles.keys()]}
              onChange={(title) => setEstimationId(titles.get(title))}
            />
          )}
          <Button variant="secondary" to={`/projects/${id}/advice`} icon={Sparkles}>
            AI Budget Suggestion
          </Button>
          {canEdit && (
            <Button variant="secondary" to={`/projects/${id}/import`} icon={FileSpreadsheet}>
              Import Estimation
            </Button>
          )}
        </>,
      )}
      {imported && (
        <p role="status" className="mb-6 flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">
          <CircleCheck size={18} aria-hidden="true" /> “{imported}” was imported. Its items are priced below.
        </p>
      )}
      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4 2xl:gap-6">
        <StatCard
          icon={Calculator}
          label="Expected Cost"
          value={pricedCount ? range(data.low, data.high) : '—'}
          note={pricedCount ? 'Lowest to highest available prices' : 'No items are priced yet'}
        />
        <StatCard icon={Wallet} label="Planned Budget" value={formatBDT(project.budget)} note="For the whole project" />
        <StatCard
          icon={Scale}
          label="Compared With Budget"
          value={pricedCount ? budget.value : '—'}
          note={pricedCount ? budget.note : 'No items are priced yet'}
        />
        <StatCard
          icon={TriangleAlert}
          label="Items To Match"
          value={data.flagged}
          note={data.flagged ? 'Not included in the total' : 'Every item is priced'}
        />
      </div>
      <FormError message={actionError || listings.error} />
      <Card className={actionError || listings.error ? 'mt-4' : ''}>
        <h2 className="px-6 py-4 text-lg font-semibold">{data.estimations.find((e) => e.id === data.estimationId).title}</h2>
        <div className="relative overflow-x-auto">
          <table className="w-full min-w-[1100px] text-sm">
            <TableHead columns={['Item', 'Quantity', 'Unit price', 'Total cost', 'Status', ...(canEdit ? ['Actions'] : [])]} />
            <tbody>
              {data.items.map((item) => (
                <ItemRow
                  key={item.id}
                  item={item}
                  canEdit={canEdit}
                  onMatch={() => setMatching(item)}
                  onClear={() => clear(item)}
                />
              ))}
            </tbody>
          </table>
        </div>
        <p className="px-6 py-4 text-sm text-muted">
          Items are matched by material, size and unit. Out-of-stock products are left out. Check each match before you
          buy.
        </p>
      </Card>
      <MatchDialog
        item={listings.data && matching}
        products={(listings.data ?? []).filter((p) => p.seller.type === matching?.category)}
        onClose={() => setMatching(null)}
        onConfirm={async (choice) => {
          await change('PUT', `${base}/items/${matching.id}/match`, choice)
          setMatching(null)
        }}
      />
    </>
  )
}
