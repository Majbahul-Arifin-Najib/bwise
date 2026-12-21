// Member-3 (3.5): activity dashboards for project managers and sellers.
import {
  Award, BarChart3, Building2, ClipboardList, Handshake, Navigation, Send, ShoppingCart, Star, Wallet,
} from 'lucide-react'
import { Link } from 'react-router'
import LoadState from '../components/LoadState.jsx'
import { BestSellerBadge, RatingText } from '../components/Stars.jsx'
import { Button, Card, PageHeader, Pill, StatCard } from '../components/ui.jsx'
import { formatDate, plural } from '../lib/dates.js'
import { formatBDT } from '../lib/numbers.js'
import { capitalise, offerStatus } from '../lib/offers.js'
import { useLoad } from '../lib/useLoad.js'
import { useStore } from '../store.jsx'
import { RankingList } from './BestSellersPage.jsx'

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const BAR_COLOURS = { budget: 'bg-blue-500', expected: 'bg-amber-400', ordered: 'bg-green-600' }
const STATUS_ORDER = ['pending', 'countered', 'accepted', 'rejected']
const STATUS_BARS = { pending: 'bg-blue-500', countered: 'bg-amber-400', accepted: 'bg-green-600', rejected: 'bg-red-500' }

function Panel({ title, icon: Icon, action, children }) {
  return (
    <Card>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
        <h2 className="flex items-center gap-2 text-lg font-semibold">
          {Icon && <Icon size={20} className="text-action" aria-hidden="true" />} {title}
        </h2>
        {action}
      </div>
      {children}
    </Card>
  )
}

function Empty({ children }) {
  return <p className="px-5 py-10 text-center text-sm text-muted">{children}</p>
}

/** Horizontal bars, each a share of the largest value. `rows` are [label, value, colour class]. */
function Bars({ rows, format = formatBDT }) {
  const largest = Math.max(1, ...rows.map(([, value]) => value || 0))
  return (
    <dl className="grid gap-1.5">
      {rows.map(([label, value, colour]) => (
        <div key={label} className="grid grid-cols-[7.5rem_minmax(0,1fr)] items-center gap-3 text-[13px]">
          <dt className="text-muted">{label}</dt>
          <dd className="flex items-center gap-2">
            <span className="h-3 flex-1 overflow-hidden rounded-full bg-gray-100">
              <span
                className={`block h-full rounded-full ${colour}`}
                style={{ width: `${Math.round(((value || 0) / largest) * 100)}%` }}
              />
            </span>
            <span className="w-32 shrink-0 text-right font-medium">{value == null ? '—' : format(value)}</span>
          </dd>
        </div>
      ))}
    </dl>
  )
}

function OfferStatusBreakdown({ counts }) {
  const total = STATUS_ORDER.reduce((sum, status) => sum + counts[status], 0)
  if (!total) return <Empty>No offers yet.</Empty>
  return (
    <div className="grid gap-3 px-5 py-5">
      <div className="flex h-4 overflow-hidden rounded-full bg-gray-100" aria-hidden="true">
        {STATUS_ORDER.map((status) =>
          counts[status] ? (
            <span key={status} className={STATUS_BARS[status]} style={{ width: `${(counts[status] / total) * 100}%` }} />
          ) : null,
        )}
      </div>
      <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
        {STATUS_ORDER.map((status) => (
          <li key={status} className="inline-flex items-center gap-1.5">
            <span className={`size-2.5 rounded-full ${STATUS_BARS[status]}`} aria-hidden="true" />
            {capitalise(status)}: <span className="font-semibold">{counts[status]}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

function RecentOffers({ offers, role }) {
  if (!offers.length) return <Empty>No offers yet.</Empty>
  return (
    <ul className="divide-y divide-line">
      {offers.map((offer) => {
        const status = offerStatus(offer, role)
        const to = role === 'seller' ? '/orders' : `/projects/${offer.project.id}/offers`
        return (
          <li key={offer.id}>
            <Link to={to} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 hover:bg-gray-50">
              <span className="min-w-0">
                <span className="block text-[15px] font-medium break-words">
                  {role === 'seller' ? offer.requirement : offer.seller.name}
                </span>
                <span className="block text-[13px] text-muted">
                  {offer.project.name} · {formatDate(offer.updatedAt)}
                </span>
              </span>
              <span className="flex items-center gap-3">
                <span className="text-sm font-semibold">{formatBDT(offer.total)}</span>
                <Pill label={offer.order ? `Order ${offer.order.status}` : status.label} tone={status.tone} />
              </span>
            </Link>
          </li>
        )
      })}
    </ul>
  )
}

function TopSellers({ categories }) {
  return (
    <Panel
      title="Best sellers"
      icon={Award}
      action={
        <Link to="/best-sellers" className="text-sm font-medium text-action hover:underline">
          See all
        </Link>
      }
    >
      {categories.map((category) => (
        <div key={category.type} className="border-b border-line last:border-b-0">
          <h3 className="px-5 pt-4 text-[13px] font-semibold tracking-wide text-muted uppercase">{category.label}</h3>
          {category.sellers.length ? <RankingList sellers={category.sellers} compact /> : <Empty>No sellers yet.</Empty>}
        </div>
      ))}
    </Panel>
  )
}

function ManagerDashboard({ data }) {
  const { summary } = data
  const expected =
    summary.expectedHigh > 0
      ? summary.expectedLow === summary.expectedHigh
        ? formatBDT(summary.expectedHigh)
        : `${formatBDT(summary.expectedLow)} – ${formatBDT(summary.expectedHigh)}`
      : 'No estimation yet'
  return (
    <>
      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard icon={Building2} label="Projects" value={summary.projects} note={`${summary.activeProjects} active`} />
        <StatCard icon={Wallet} label="Planned budget" value={formatBDT(summary.plannedBudget)} note={`Expected material cost: ${expected}`} />
        <StatCard
          icon={Handshake}
          label="Offers received"
          value={summary.offers}
          note={`${summary.offerStatus.pending} waiting for you · ${summary.openRequirements} open ${summary.openRequirements === 1 ? 'requirement' : 'requirements'}`}
        />
        <StatCard icon={ShoppingCart} label="Ordered" value={formatBDT(summary.ordered)} note={`${plural(summary.orders, 'order')}, ${summary.completedOrders} completed`} />
      </div>
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="grid gap-6">
          <Panel title="Budget, expected cost and orders by project" icon={BarChart3}>
            {data.projects.length ? (
              <ul className="divide-y divide-line">
                {data.projects.map((project) => (
                  <li key={project.id} className="grid gap-2 px-5 py-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <Link to={`/projects/${project.id}`} className="text-[15px] font-semibold hover:underline">
                        {project.name}
                      </Link>
                      <span className="text-[13px] text-muted">
                        {project.status} · {plural(project.offers, 'offer')} · {plural(project.openRequirements, 'open requirement')}
                      </span>
                    </div>
                    <Bars
                      rows={[
                        ['Planned budget', project.plannedBudget, BAR_COLOURS.budget],
                        ['Expected (high)', project.expectedHigh || null, BAR_COLOURS.expected],
                        ['Ordered', project.ordered, BAR_COLOURS.ordered],
                      ]}
                    />
                  </li>
                ))}
              </ul>
            ) : (
              <Empty>
                No projects yet. <Link to="/projects/new" className="font-medium text-action hover:underline">Create one</Link>.
              </Empty>
            )}
          </Panel>
          <Panel title="Offers by status" icon={Handshake}>
            <OfferStatusBreakdown counts={summary.offerStatus} />
          </Panel>
          <Panel title="Recent offers" icon={Send}>
            <RecentOffers offers={data.recentOffers} role="project_manager" />
          </Panel>
        </div>
        <div className="grid gap-6">
          <Card className="grid gap-3 p-5">
            <Button variant="secondary" icon={ClipboardList} to="/my-requirements">
              My requirements
            </Button>
            <Button variant="secondary" icon={Navigation} to="/nearby">
              Find nearby sellers
            </Button>
          </Card>
          <TopSellers categories={data.bestSellers} />
        </div>
      </div>
    </>
  )
}

function monthLabel(key) {
  return `${MONTHS[+key.slice(5, 7) - 1]} ${key.slice(2, 4)}`
}

function SellerDashboard({ data }) {
  const { summary } = data
  return (
    <>
      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard icon={ClipboardList} label="Requirements for you" value={summary.openRequirements} note="Open, with items you supply" />
        <StatCard icon={Send} label="Offers sent" value={summary.offers} note={`${summary.waitingOffers} still open`} />
        <StatCard icon={ShoppingCart} label="Sales" value={formatBDT(summary.sales)} note={`${plural(summary.orders, 'order')}, ${summary.completedOrders} completed`} />
        <StatCard
          icon={Star}
          label="Rating"
          value={summary.rating == null ? '—' : `${summary.rating.toFixed(1)} / 5`}
          note={summary.rank ? `Ranked ${summary.rank} of ${summary.outOf}${summary.isBestSeller ? ' · Best seller' : ''}` : 'No reviews yet'}
        />
      </div>
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="grid gap-6">
          <Panel title="Sales in the last 6 months" icon={BarChart3}>
            <div className="px-5 py-5">
              <Bars rows={data.monthlySales.map(({ month, sales }) => [monthLabel(month), sales, BAR_COLOURS.ordered])} />
            </div>
          </Panel>
          <Panel
            title="Requirements you can supply"
            icon={ClipboardList}
            action={
              <Link to="/requirements" className="text-sm font-medium text-action hover:underline">
                See all
              </Link>
            }
          >
            {data.matchingRequirements.length ? (
              <ul className="divide-y divide-line">
                {data.matchingRequirements.map((r) => (
                  <li key={r.id}>
                    <Link to={`/requirements/${r.id}/offer`} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 hover:bg-gray-50">
                      <span className="min-w-0">
                        <span className="block text-[15px] font-medium break-words">{r.title}</span>
                        <span className="block text-[13px] text-muted">
                          {r.area} · {plural(r.itemCount, 'item')} for you
                          {r.neededBy && ` · needed by ${formatDate(r.neededBy)}`}
                        </span>
                      </span>
                      {r.myOffer ? (
                        <Pill label={`You offered: ${r.myOffer}`} tone="bg-gray-100 text-gray-700" />
                      ) : (
                        <span className="text-sm font-medium text-action">Send offer</span>
                      )}
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <Empty>No open requirements for you right now.</Empty>
            )}
          </Panel>
          <Panel title="Your recent offers" icon={Send}>
            <RecentOffers offers={data.recentOffers} role="seller" />
          </Panel>
        </div>
        <div className="grid gap-6">
          <Card className="grid gap-2 p-5">
            <p className="flex flex-wrap items-center gap-2 text-[15px] font-semibold">
              Your standing {summary.isBestSeller && <BestSellerBadge />}
            </p>
            <RatingText average={summary.rating} count={summary.reviewCount} />
            <Button variant="secondary" icon={Navigation} to="/nearby">
              Nearby sellers & your shop location
            </Button>
          </Card>
          <TopSellers categories={data.bestSellers} />
        </div>
      </div>
    </>
  )
}

export default function DashboardPage() {
  const { account } = useStore()
  const { data, error, retry } = useLoad('/dashboard')
  return (
    <>
      <PageHeader
        title="Dashboard"
        subtitle={
          account.role === 'seller'
            ? 'Requirements you can supply, your offers and sales, and how buyers rate you.'
            : 'Your projects at a glance: budgets, expected costs, offers and orders.'
        }
      />
      {!data && <LoadState error={error} retry={retry} />}
      {data?.role === 'seller' && <SellerDashboard data={data} />}
      {data?.role === 'project_manager' && <ManagerDashboard data={data} />}
    </>
  )
}
