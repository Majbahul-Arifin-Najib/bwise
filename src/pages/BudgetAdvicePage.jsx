import { useState } from 'react'
import { Calculator, Info, PiggyBank, Scale, Sparkles, TriangleAlert, Wallet } from 'lucide-react'
import { Navigate, useParams } from 'react-router'
import { FilterSelect, FormError } from '../components/fields.jsx'
import LoadState from '../components/LoadState.jsx'
import { Button, Card, PageHeader, StatCard, TableHead } from '../components/ui.jsx'
import { formatDateTime } from '../lib/dates.js'
import { formatBDT, formatNumber } from '../lib/numbers.js'
import { useLoad } from '../lib/useLoad.js'
import { useStore } from '../store.jsx'

const POSITIONS = {
  within: { label: 'Within budget', note: 'Even at the highest prices' },
  'partly over': { label: 'Could go over', note: 'Over budget at the highest prices' },
  over: { label: 'Over budget', note: 'Even at the lowest prices' },
}

const range = (low, high) => (low === high ? formatBDT(low) : `${formatBDT(low)} – ${formatBDT(high)}`)

function Section({ title, children }) {
  return (
    <Card>
      <h2 className="border-b border-line px-6 py-4 text-lg font-semibold">{title}</h2>
      {children}
    </Card>
  )
}

function ApiKeySetup({ message }) {
  return (
    <Card className="mb-6 p-5">
      <div className="flex items-start gap-3">
        <Info size={20} className="mt-0.5 shrink-0 text-yellow-800" aria-hidden="true" />
        <div className="min-w-0">
          <h2 className="font-semibold">Claude API key needs attention</h2>
          <p role="alert" className="mt-1 text-sm text-muted">
            {message}
          </p>
          <ol className="mt-4 list-decimal space-y-2 pl-5 text-sm">
            <li>
              Create or copy an API key in the{' '}
              <a
                href="https://platform.claude.com"
                target="_blank"
                rel="noreferrer"
                className="font-medium text-action underline"
              >
                Claude Console
              </a>
              , under API Keys.
            </li>
            <li>
              Add this line to <code>backend/.env</code>, replacing the example value:
              <pre className="mt-2 overflow-x-auto rounded-lg bg-gray-50 px-3 py-2">
                <code>ANTHROPIC_API_KEY=your-claude-api-key</code>
              </pre>
            </li>
            <li>Save the file and restart BuildWise. Online, add it to the hosting site's environment variables and redeploy.</li>
          </ol>
          <p className="mt-3 text-xs text-muted">
            Keep the real key in the backend only. Do not paste it into this page, frontend code, or a commit.
            Each suggestion is a request billed to the Anthropic account that owns the key.
          </p>
        </div>
      </div>
    </Card>
  )
}

function Advice({ result }) {
  const { facts, advice } = result
  const why = Object.fromEntries(advice.costDrivers.map((d) => [d.item, d.why]))
  const tips = Object.fromEntries(advice.savings.map((s) => [s.item, s.suggestion]))
  const position = POSITIONS[facts.budget.position]
  const { expectedCost: cost } = facts
  const cell = 'px-6 py-4 align-top'

  return (
    <div className="grid grid-cols-1 gap-6">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4 2xl:gap-6">
        <StatCard icon={Calculator} label="Expected Material Cost" value={range(cost.low, cost.high)} note={`${cost.pricedItems} priced items`} />
        <StatCard icon={Wallet} label="Planned Budget" value={formatBDT(facts.budget.planned)} note="For the whole project" />
        <StatCard
          icon={Scale}
          label="Share Of Budget"
          value={
            cost.shareOfBudgetAtLowest === cost.shareOfBudgetAtHighest
              ? `${cost.shareOfBudgetAtLowest}%`
              : `${cost.shareOfBudgetAtLowest}–${cost.shareOfBudgetAtHighest}%`
          }
          note="Taken by these materials"
        />
        <StatCard icon={TriangleAlert} label="Budget Check" value={position.label} note={position.note} />
      </div>

      <Section title="Summary">
        <div className="grid gap-3 p-6 text-[15px] leading-relaxed">
          <p>{advice.summary}</p>
          <p>{advice.budget}</p>
        </div>
      </Section>

      <Section title="What costs the most">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[860px] text-sm">
            <TableHead columns={['Item', 'Quantity', 'Expected cost', 'Share of total', 'Why it matters']} />
            <tbody>
              {facts.costDrivers.map((driver) => (
                <tr key={driver.item} className="border-b border-line">
                  <td className={`${cell} font-semibold`}>{driver.item}</td>
                  <td className={`${cell} whitespace-nowrap`}>
                    {formatNumber(driver.quantity)} {driver.unit}
                  </td>
                  <td className={`${cell} whitespace-nowrap`}>{range(driver.low, driver.high)}</td>
                  <td className={`${cell} w-48`}>
                    <p className="mb-1.5 font-medium">{driver.shareOfHighest}%</p>
                    <div className="h-2 overflow-hidden rounded-full bg-gray-100" aria-hidden="true">
                      <div className="h-full rounded-full bg-action" style={{ width: `${driver.shareOfHighest}%` }} />
                    </div>
                  </td>
                  <td className={`${cell} text-muted`}>{why[driver.item] ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Ways to save">
        {facts.savings.length ? (
          <ul className="divide-y divide-line">
            {facts.savings.map((saving) => (
              <li key={saving.item} className="grid gap-4 px-6 py-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_12rem]">
                <div>
                  <p className="font-semibold">{saving.item}</p>
                  <p className="mt-1 text-sm text-muted">{tips[saving.item] ?? `${saving.sellerCount} sellers have it.`}</p>
                </div>
                <div className="grid gap-1 text-sm">
                  <p>
                    <span className="text-muted">Lowest: </span>
                    {saving.cheapest.product} from <span className="font-medium">{saving.cheapest.seller}</span>,{' '}
                    {formatBDT(saving.cheapest.unitPrice)} / {saving.cheapest.unit.toLowerCase()}
                  </p>
                  <p>
                    <span className="text-muted">Highest: </span>
                    {saving.dearest.product} from {saving.dearest.seller}, {formatBDT(saving.dearest.unitPrice)} /{' '}
                    {saving.dearest.unit.toLowerCase()}
                  </p>
                </div>
                <div className="lg:text-right">
                  <p className="text-[13px] text-muted">Can save up to</p>
                  <p className="text-lg font-bold text-green-700">{formatBDT(saving.saving)}</p>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="px-6 py-6 text-sm text-muted">
            No cheaper seller was found: every priced item has a single price in the marketplace right now.
          </p>
        )}
      </Section>

      {advice.recommendations?.length > 0 && (
        <Section title="Practical ways to reduce costs">
          <ul className="grid list-disc gap-2 py-5 pr-6 pl-11 text-[15px]">
            {advice.recommendations.map((recommendation) => (
              <li key={recommendation}>{recommendation}</li>
            ))}
          </ul>
        </Section>
      )}

      <Section title="Check before you buy">
        <ul className="grid list-disc gap-2 py-5 pr-6 pl-11 text-[15px]">
          {advice.cautions.map((caution) => (
            <li key={caution}>{caution}</li>
          ))}
        </ul>
        {facts.unpriced.length > 0 && (
          <p className="border-t border-line px-6 py-4 text-sm text-muted">
            Not in the totals: {facts.unpriced.map((u) => `${u.item} (${u.reason})`).join(', ')}.
          </p>
        )}
      </Section>
      <p className="text-[13px] text-muted">
        Written by AI ({result.model}) on {formatDateTime(result.createdAt)} for “{facts.estimation.title}”, using
        marketplace prices at that time.
      </p>
    </div>
  )
}

export default function BudgetAdvicePage() {
  const { id } = useParams()
  const { projects, request } = useStore()
  const base = `/projects/${encodeURIComponent(id)}`
  const saved = useLoad(`${base}/advice`)
  const cost = useLoad(`${base}/cost`)
  const [estimationId, setEstimationId] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const project = projects.find((p) => p.id === id)
  if (!project) return <Navigate to="/projects" replace />

  const estimations = cost.data?.estimations ?? []
  const titles = new Map(estimations.map((e) => [`${e.title} (#${e.id})`, e.id]))
  const result = saved.data?.latest
  const pageError = error || saved.error || cost.error
  const needsApiKey = Boolean(pageError && /ANTHROPIC_API_KEY/i.test(pageError))
  const chosen = estimationId ?? result?.estimationId ?? estimations[0]?.id
  const chosenTitle = [...titles].find(([, value]) => value === chosen)?.[0]

  const generate = async () => {
    setBusy(true)
    setError('')
    const controller = new AbortController()
    const timeout = setTimeout(() => controller.abort(), 100000)
    try {
      saved.setData(
        await request('POST', `${base}/advice`, chosen ? { estimationId: chosen } : {}, controller.signal),
      )
    } catch (problem) {
      setError(
        problem.name === 'AbortError'
          ? 'The AI request timed out. Please try again in a moment.'
          : problem.message,
      )
    } finally {
      clearTimeout(timeout)
      setBusy(false)
    }
  }

  const loading = (!saved.data && !saved.error) || (!cost.data && !cost.error)
  return (
    <>
      <PageHeader
        crumbs={[
          { label: 'Projects', to: '/projects' },
          { label: project.name, to: base },
          { label: 'AI budget suggestion' },
        ]}
        title="AI budget suggestion"
        subtitle="An explanation of your expected material cost, how it compares with your budget, and where to save."
        actions={
          <>
            {titles.size > 1 && chosenTitle && (
              <FilterSelect
                label="Estimation"
                value={chosenTitle}
                options={[...titles.keys()]}
                onChange={(title) => setEstimationId(titles.get(title))}
              />
            )}
            {estimations.length > 0 && (
              <Button icon={Sparkles} disabled={busy} onClick={generate}>
                {busy ? 'Writing suggestion…' : result ? 'Write a new suggestion' : 'Write suggestion'}
              </Button>
            )}
          </>
        }
      />
      <div
        role="note"
        className="mb-6 flex gap-3 rounded-xl border border-amber-200 bg-amber-50 px-5 py-4 text-sm text-yellow-900"
      >
        <Info size={20} className="mt-0.5 shrink-0" aria-hidden="true" />
        <p>
          <span className="font-semibold">Review this before you buy anything.</span> The suggestion is written by AI
          from current marketplace prices. Prices change, and the AI can be wrong. Confirm prices, quantities and
          delivery with the sellers.
        </p>
      </div>
      {busy && (
        <p role="status" className="mb-6 text-sm text-muted">
          Writing the suggestion. This can take up to a minute.
        </p>
      )}
      {needsApiKey ? <ApiKeySetup message={pageError} /> : <FormError message={pageError} />}
      {loading ? (
        <LoadState />
      ) : result ? (
        <div className={error ? 'mt-6' : ''}>
          <Advice result={result} />
        </div>
      ) : (
        cost.data && (
          <Card className={`flex flex-col items-center px-6 py-16 text-center ${error ? 'mt-6' : ''}`}>
            <PiggyBank size={44} className="text-muted" aria-hidden="true" />
            <h2 className="mt-5 text-xl font-bold">
              {estimations.length ? 'No suggestion yet' : 'Import an estimation first'}
            </h2>
            <p className="mt-2 mb-6 max-w-xl text-muted">
              {estimations.length
                ? 'BuildWise prices your estimation with marketplace products, then asks Claude to explain the result. The items, quantities, prices and seller names are sent to Anthropic for this.'
                : 'The suggestion explains the expected cost of an estimation, so this project needs one first.'}
            </p>
            {estimations.length ? (
              <Button icon={Sparkles} disabled={busy} onClick={generate}>
                {busy ? 'Writing suggestion…' : 'Write suggestion'}
              </Button>
            ) : (
              project.status !== 'Closed' && <Button to={`${base}/import`}>Import Estimation</Button>
            )}
          </Card>
        )
      )}
    </>
  )
}
