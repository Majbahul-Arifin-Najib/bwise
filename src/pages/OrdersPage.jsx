import { useState } from 'react'
import { ChevronDown, CircleCheck, ClipboardList, Handshake, Inbox, PackageCheck, Pencil, TrendingUp, Truck, Undo2 } from 'lucide-react'
import { useLocation } from 'react-router'
import Dialog, { DialogFooter } from '../components/Dialog.jsx'
import { FormError } from '../components/fields.jsx'
import LoadState from '../components/LoadState.jsx'
import OfferDetails, { OrderSteps } from '../components/OfferDetails.jsx'
import { Button, Card, FilterTabs, PageHeader, Pill, StatCard } from '../components/ui.jsx'
import { plural } from '../lib/dates.js'
import { formatBDT } from '../lib/numbers.js'
import { comparison, offerStatus } from '../lib/offers.js'
import { useLoad } from '../lib/useLoad.js'
import { useStore } from '../store.jsx'

const NEXT = {
  confirmed: { status: 'delivered', label: 'Mark Delivered', icon: Truck },
  delivered: { status: 'completed', label: 'Mark Completed', icon: CircleCheck },
}
const TABS = ['Orders', 'Open offers', 'Closed offers']

/** Confirms the two actions a seller cannot take back. */
const CONFIRM = {
  withdraw: {
    title: 'Withdraw this offer?',
    text: (offer) => `The buyer will no longer see your offer for “${offer.requirement.title}”. You can send a new one later.`,
    button: 'Withdraw Offer',
    path: (offer) => `/offers/${offer.id}/withdraw`,
  },
  acceptCounter: {
    icon: Handshake,
    title: 'Accept the counter offer?',
    text: (offer) => `It becomes a confirmed order of ${formatBDT(offer.counterTotal)} for “${offer.requirement.title}”.`,
    button: 'Accept Counter Offer',
    path: (offer) => `/offers/${offer.id}/accept-counter`,
  },
}

function OfferRow({ offer, busy, onAction }) {
  const [open, setOpen] = useState(false)
  const status = offerStatus(offer, 'seller')
  const compared = comparison(offer.expected)
  const isOpen = ['pending', 'countered'].includes(offer.status)
  const requirementOpen = offer.requirement.status === 'open'
  const next = offer.order && NEXT[offer.order.status]
  return (
    <li className="rounded-xl border border-line bg-white">
      <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-[15px] font-semibold break-words">{offer.requirement.title}</p>
            {offer.order ? <Pill label={`Order ${offer.order.code}`} tone="bg-green-100 text-green-800" /> : <Pill {...status} />}
          </div>
          <p className="mt-1 text-sm text-muted">
            {offer.requirement.project} · {offer.requirement.manager} · {plural(offer.items.length, 'item')}
            {!requirementOpen && !offer.order && ' · requirement closed'}
          </p>
        </div>
        <div className="text-right">
          <p className="text-lg font-bold">{formatBDT(offer.order?.total ?? offer.total)}</p>
          <p className={`text-[13px] ${compared.tone}`}>{compared.text}</p>
        </div>
      </div>
      {offer.order && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-green-50/50 px-5 py-3">
          <OrderSteps order={offer.order} />
          {next && (
            <Button icon={next.icon} disabled={busy} onClick={() => onAction('status', offer, next.status)}>
              {next.label}
              <span className="sr-only"> for order {offer.order.code}</span>
            </Button>
          )}
        </div>
      )}
      {offer.status === 'countered' && (
        <p className="border-t border-line bg-amber-50/60 px-5 py-3 text-sm">
          The buyer proposed <span className="font-semibold">{formatBDT(offer.counterTotal)}</span>
          {offer.counterNote && ` · “${offer.counterNote}”`}
        </p>
      )}
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-5 py-3">
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen((value) => !value)}
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-action hover:underline"
        >
          <ChevronDown size={16} className={open ? 'rotate-180' : ''} aria-hidden="true" />
          {open ? 'Hide details' : 'Show items and terms'}
        </button>
        <div className="flex flex-wrap gap-2">
          {isOpen && (
            <Button variant="dangerOutline" icon={Undo2} onClick={() => onAction('withdraw', offer)}>
              Withdraw
            </Button>
          )}
          {isOpen && requirementOpen && (
            <Button variant="secondary" icon={Pencil} to={`/requirements/${offer.requirement.id}/offer`}>
              Revise
            </Button>
          )}
          {offer.status === 'countered' && requirementOpen && (
            <Button icon={Handshake} onClick={() => onAction('acceptCounter', offer)}>
              Accept {formatBDT(offer.counterTotal)}
            </Button>
          )}
        </div>
      </div>
      {open && (
        <div className="border-t border-line">
          <OfferDetails offer={offer} />
        </div>
      )}
    </li>
  )
}

export default function OrdersPage() {
  const { request } = useStore()
  const { data, error, retry, setData } = useLoad('/offers')
  const [tab, setTab] = useState(TABS[0])
  const [confirming, setConfirming] = useState(null)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')
  const sentNotice = useLocation().state?.notice
  const [notice, setNotice] = useState(sentNotice ?? '')

  const header = (
    <PageHeader
      title="Orders & offers"
      subtitle="Price offers you sent on open requirements, and the orders buyers confirmed."
      actions={
        <Button variant="secondary" icon={ClipboardList} to="/requirements">
          Open Requirements
        </Button>
      }
    />
  )
  if (!data)
    return (
      <>
        {header}
        <LoadState error={error} retry={retry} />
      </>
    )

  const replace = (changed) => setData(data.map((offer) => (offer.id === changed.id ? changed : offer)))
  const run = async (method, path, body, message) => {
    setBusy(true)
    setActionError('')
    try {
      const changed = await request(method, path, body)
      replace(changed)
      setNotice(message(changed))
      return true
    } catch (problem) {
      setActionError(problem.message)
      return false
    } finally {
      setBusy(false)
    }
  }
  const onAction = (kind, offer, status) => {
    setNotice('')
    if (kind === 'status')
      run('POST', `/orders/${offer.order.id}/status`, { status }, (o) => `Order ${o.order.code} marked ${status}.`)
    else setConfirming({ kind, offer })
  }

  const orders = data.filter((o) => o.order)
  const open = data.filter((o) => ['pending', 'countered'].includes(o.status))
  const closed = data.filter((o) => !o.order && !open.includes(o))
  const lists = { Orders: orders, 'Open offers': open, 'Closed offers': closed }
  const sales = orders.filter((o) => o.order.status === 'completed').reduce((sum, o) => sum + o.order.total, 0)
  const confirm = confirming && CONFIRM[confirming.kind]
  const empty = {
    Orders: 'No orders yet. When a buyer accepts your offer, it appears here.',
    'Open offers': 'No open offers. Send one from the open requirements.',
    'Closed offers': 'No rejected, withdrawn or expired offers.',
  }

  return (
    <>
      {header}
      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4 2xl:gap-6">
        <StatCard icon={Inbox} label="Open Offers" value={open.length} note={`${open.filter((o) => o.status === 'countered').length} with a counter offer`} />
        <StatCard icon={Truck} label="Orders To Deliver" value={orders.filter((o) => o.order.status === 'confirmed').length} note="Confirmed, not delivered yet" />
        <StatCard icon={PackageCheck} label="Completed Orders" value={orders.filter((o) => o.order.status === 'completed').length} note={`Out of ${plural(orders.length, 'order')}`} />
        <StatCard icon={TrendingUp} label="Completed Sales" value={formatBDT(sales)} note="Total of completed orders" />
      </div>
      {notice && (
        <p role="status" className="mb-6 flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">
          <CircleCheck size={18} aria-hidden="true" /> {notice}
        </p>
      )}
      <FormError message={actionError} />
      <Card className={actionError ? 'mt-4' : ''}>
        <div className="border-b border-line px-6 py-4">
          <FilterTabs tabs={TABS.map((label) => ({ label, count: lists[label].length }))} active={tab} onChange={setTab} />
        </div>
        {lists[tab].length ? (
          <ul className="grid grid-cols-1 gap-4 p-6">
            {lists[tab].map((offer) => (
              <OfferRow key={offer.id} offer={offer} busy={busy} onAction={onAction} />
            ))}
          </ul>
        ) : (
          <p className="px-6 py-12 text-center text-muted">{empty[tab]}</p>
        )}
        {tab === 'Orders' && orders.length > 0 && (
          <p className="px-6 pb-5 text-[13px] text-muted">
            Mark an order delivered when the materials reach the site, and completed when the buyer has everything.
          </p>
        )}
      </Card>
      <Dialog
        open={Boolean(confirming)}
        onClose={() => {
          setConfirming(null)
          setActionError('')
        }}
        icon={confirm?.icon}
        title={confirm?.title}
        text={confirming && confirm.text(confirming.offer)}
      >
        {actionError && (
          <div className="mt-4 px-6 sm:px-7">
            <FormError message={actionError} />
          </div>
        )}
        <DialogFooter>
          <Button variant="secondary" onClick={() => setConfirming(null)}>
            Cancel
          </Button>
          <Button
            variant={confirming?.kind === 'withdraw' ? 'danger' : 'primary'}
            disabled={busy}
            onClick={async () => {
              const { kind, offer } = confirming
              const ok = await run('POST', confirm.path(offer), undefined, (o) =>
                kind === 'withdraw' ? 'Offer withdrawn.' : `Counter offer accepted. Order ${o.order.code} is confirmed.`,
              )
              if (ok) setConfirming(null)
            }}
          >
            {confirm?.button}
          </Button>
        </DialogFooter>
      </Dialog>
    </>
  )
}
