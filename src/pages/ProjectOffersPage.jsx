import { useState } from 'react'
import { ChevronDown, CircleCheck, ClipboardList, Handshake, Inbox, PackageCheck, Reply, Wallet, X } from 'lucide-react'
import { Link, Navigate, useParams } from 'react-router'
import Dialog, { DialogFooter } from '../components/Dialog.jsx'
import { FormError, MoneyInput, TextArea } from '../components/fields.jsx'
import LoadState from '../components/LoadState.jsx'
import OfferDetails, { OrderSteps } from '../components/OfferDetails.jsx'
import { Button, Card, PageHeader, Pill, StatCard } from '../components/ui.jsx'
import { formatDate, plural } from '../lib/dates.js'
import { formatBDT, parseNumber } from '../lib/numbers.js'
import { comparison, offerStatus } from '../lib/offers.js'
import { useForm } from '../lib/useForm.js'
import { useLoad } from '../lib/useLoad.js'
import { useStore } from '../store.jsx'

const DECISIONS = {
  accept: {
    icon: Handshake,
    title: 'Accept this offer?',
    text: (offer) =>
      `It becomes a confirmed order of ${formatBDT(offer.total)} with ${offer.seller.name}, who then updates its delivery status.`,
    button: 'Accept Offer',
  },
  counter: {
    icon: Reply,
    title: 'Counter this offer',
    text: (offer) => `Propose a lower total than ${formatBDT(offer.total)}. ${offer.seller.name} can accept it or revise the offer.`,
    button: 'Send Counter Offer',
  },
  reject: {
    title: 'Reject this offer?',
    text: (offer) => `${offer.seller.name} will see that it was rejected. They can send a new offer while the requirement is open.`,
    button: 'Reject Offer',
  },
}

function DecisionForm({ mode, offer, onCancel, onDone }) {
  const { request } = useStore()
  const { field, setValue, handleSubmit, formError, saving } = useForm({
    initial: { total: '', note: '' },
    validate: ({ total, note }) => {
      const errors = {}
      if (mode === 'counter') {
        const amount = parseNumber(total)
        if (!total.trim()) errors.total = 'Enter the total you propose.'
        else if (!(amount > 0)) errors.total = 'Enter an amount greater than 0.'
        else if (amount >= offer.total) errors.total = `Enter less than ${formatBDT(offer.total)}.`
      }
      if (note.trim().length > 500) errors.note = 'Note must be 500 characters or fewer.'
      return errors
    },
    onSubmit: async ({ total, note }) => {
      const body = mode === 'counter' ? { total: parseNumber(total), note } : mode === 'reject' ? { note } : {}
      onDone(await request('POST', `/projects/${offer.requirement.projectId}/offers/${offer.id}/${mode}`, body))
    },
  })
  const { button } = DECISIONS[mode]
  return (
    <form onSubmit={handleSubmit} noValidate>
      <div className="mt-5 grid gap-4 px-6 sm:px-7">
        {mode === 'counter' && (
          <MoneyInput {...field('total')} setValue={(v) => setValue('total', v)} label="Your counter offer (total)" required />
        )}
        {mode !== 'accept' && (
          <TextArea
            {...field('note')}
            label={mode === 'reject' ? 'Reason (optional)' : 'Note to the seller (optional)'}
            maxLength={500}
            placeholder={mode === 'reject' ? 'For example: delivery takes too long' : 'For example: can you match the lowest price?'}
          />
        )}
        <FormError message={formError} />
      </div>
      <DialogFooter>
        <Button variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" variant={mode === 'reject' ? 'danger' : 'primary'} disabled={saving}>
          {button}
        </Button>
      </DialogFooter>
    </form>
  )
}

function OfferCard({ offer, canAct, onDecide }) {
  const [open, setOpen] = useState(offer.status === 'pending' && !offer.expired)
  const status = offerStatus(offer, 'project_manager')
  const compared = comparison(offer.expected)
  const waiting = offer.status === 'pending' && !offer.expired
  return (
    <li className="rounded-xl border border-line">
      <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-3">
            <Link to={`/sellers/${offer.seller.id}`} className="text-[15px] font-semibold text-action hover:underline">
              {offer.seller.name}
            </Link>
            <Pill {...status} />
          </div>
          <p className="mt-1 text-sm text-muted">
            {offer.seller.area} · {plural(offer.items.length, 'item')} · delivery within {plural(offer.deliveryDays, 'day')}
          </p>
        </div>
        <div className="text-right">
          <p className="text-lg font-bold">{formatBDT(offer.order?.total ?? offer.total)}</p>
          <p className={`text-[13px] ${compared.tone}`}>{compared.text}</p>
        </div>
      </div>
      {offer.order && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-green-50/50 px-5 py-3">
          <p className="text-sm">
            <span className="font-semibold">Order {offer.order.code}</span>
            <span className="text-muted"> · confirmed {formatDate(offer.order.createdAt)}</span>
          </p>
          <OrderSteps order={offer.order} />
        </div>
      )}
      {offer.status === 'countered' && (
        <p className="border-t border-line bg-amber-50/60 px-5 py-3 text-sm">
          You proposed <span className="font-semibold">{formatBDT(offer.counterTotal)}</span>. Waiting for{' '}
          {offer.seller.name} to answer.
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
        {canAct && (waiting || offer.status === 'countered') && (
          <div className="flex flex-wrap gap-2">
            <Button variant="dangerOutline" icon={X} onClick={() => onDecide('reject', offer)}>
              Reject
            </Button>
            {waiting && (
              <>
                <Button variant="secondary" icon={Reply} onClick={() => onDecide('counter', offer)}>
                  Counter
                </Button>
                <Button icon={Handshake} onClick={() => onDecide('accept', offer)}>
                  Accept
                </Button>
              </>
            )}
          </div>
        )}
      </div>
      {open && (
        <div className="border-t border-line">
          <OfferDetails offer={offer} />
        </div>
      )}
    </li>
  )
}

export default function ProjectOffersPage() {
  const { id } = useParams()
  const { projects, request } = useStore()
  const base = `/projects/${encodeURIComponent(id)}`
  const { data, error, retry, setData } = useLoad(`${base}/offers`)
  const [deciding, setDeciding] = useState(null)
  const [notice, setNotice] = useState('')
  const [publishing, setPublishing] = useState(false)
  const [publishOpen, setPublishOpen] = useState(false)
  const [publishError, setPublishError] = useState('')
  const [closing, setClosing] = useState(null)
  const [closeBusy, setCloseBusy] = useState(false)
  const [closeError, setCloseError] = useState('')

  const project = projects.find((p) => p.id === id)
  if (!project) return <Navigate to="/projects" replace />
  const isClosed = project.status === 'Closed'
  const hasOpenRequirement = data?.requirements.some((requirement) => requirement.status === 'open') ?? true

  const publish = async () => {
    setPublishing(true)
    setPublishError('')
    try {
      const requirement = await request('POST', `${base}/requirements`, {})
      setData({ requirements: [requirement, ...data.requirements] })
      setPublishOpen(false)
    } catch (problem) {
      setPublishError(problem.message)
    } finally {
      setPublishing(false)
    }
  }

  const close = async () => {
    setCloseBusy(true)
    setCloseError('')
    try {
      const requirement = await request('POST', `${base}/requirements/${closing.id}/close`, {})
      setData({
        requirements: data.requirements.map((row) => (row.id === requirement.id ? requirement : row)),
      })
      setClosing(null)
    } catch (problem) {
      setCloseError(problem.message)
    } finally {
      setCloseBusy(false)
    }
  }

  const header = (
    <PageHeader
      crumbs={[{ label: 'Projects', to: '/projects' }, { label: project.name, to: base }, { label: 'Offers & orders' }]}
      title="Offers & orders"
      subtitle="Price offers sellers sent for your published requirements, and the orders you accepted."
      actions={
        !isClosed && !hasOpenRequirement && (
          <Button icon={ClipboardList} onClick={() => setPublishOpen(true)}>
            Publish requirement
          </Button>
        )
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

  const offers = data.requirements.flatMap((r) => r.offers)
  const waiting = offers.filter((o) => o.status === 'pending' && !o.expired)
  const orders = offers.filter((o) => o.order)
  const ordered = orders.reduce((sum, o) => sum + o.order.total, 0)
  const done = (changed, message) => {
    setData({
      requirements: data.requirements.map((r) => ({
        ...r,
        offers: r.offers.map((o) => (o.id === changed.id ? changed : o)),
      })),
    })
    setDeciding(null)
    setNotice(message)
  }
  const messages = {
    accept: (o) => `Offer from ${o.seller.name} accepted. Order ${o.order?.code} is confirmed.`,
    counter: (o) => `Counter offer of ${formatBDT(o.counterTotal)} sent to ${o.seller.name}.`,
    reject: (o) => `Offer from ${o.seller.name} rejected.`,
  }
  const decision = deciding && DECISIONS[deciding.mode]

  return (
    <>
      {header}
      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4 2xl:gap-6">
        <StatCard icon={Inbox} label="Waiting For You" value={waiting.length} note="Offers to accept, counter or reject" />
        <StatCard icon={ClipboardList} label="Offers Received" value={offers.length} note={`On ${plural(data.requirements.length, 'requirement')}`} />
        <StatCard icon={PackageCheck} label="Orders" value={orders.length} note={`${orders.filter((o) => o.order.status === 'completed').length} completed`} />
        <StatCard icon={Wallet} label="Accepted Cost" value={formatBDT(ordered)} note="Total of your orders" />
      </div>
      {notice && (
        <p role="status" className="mb-6 flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">
          <CircleCheck size={18} aria-hidden="true" /> {notice}
        </p>
      )}
      {!data.requirements.length && (
        <Card className="px-6 py-16 text-center">
          <h2 className="text-xl font-bold">No requirements published yet</h2>
          <p className="mx-auto mt-2 max-w-xl text-muted">
            Publish your latest saved estimation so sellers can see its items and quantities and send price offers.
          </p>
          {!isClosed && (
            <Button className="mt-6" icon={ClipboardList} onClick={() => setPublishOpen(true)}>
              Publish requirement
            </Button>
          )}
        </Card>
      )}
      <div className="grid grid-cols-1 gap-6">
        {data.requirements.map((requirement) => (
          <Card key={requirement.id}>
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-6 py-4">
              <div>
                <h2 className="text-lg font-semibold break-words">{requirement.title}</h2>
                <p className="text-sm text-muted">
                  Published {formatDate(requirement.publishedAt)} · {plural(requirement.itemCount, 'item')}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <Pill
                  label={requirement.status === 'open' ? 'Open' : 'Closed'}
                  tone={requirement.status === 'open' ? 'bg-green-100 text-green-800' : 'bg-gray-200 text-gray-700'}
                />
                {!isClosed && requirement.status === 'open' && (
                  <Button variant="dangerOutline" icon={X} onClick={() => setClosing(requirement)}>
                    Close requirement
                  </Button>
                )}
              </div>
            </div>
            {requirement.offers.length ? (
              <ul className="grid grid-cols-1 gap-4 p-6">
                {requirement.offers.map((offer) => (
                  <OfferCard
                    key={offer.id}
                    offer={offer}
                    canAct={!isClosed && requirement.status === 'open'}
                    onDecide={(mode, chosen) => {
                      setNotice('')
                      setDeciding({ mode, offer: chosen })
                    }}
                  />
                ))}
              </ul>
            ) : (
              <p className="px-6 py-8 text-center text-muted">No offers yet. Sellers who supply these items can send one.</p>
            )}
          </Card>
        ))}
      </div>
      <Dialog
        open={publishOpen}
        onClose={() => !publishing && setPublishOpen(false)}
        title="Publish this requirement?"
        text="The items and quantities from your latest saved estimation will be visible to sellers, who can then send price offers."
      >
        <div className="px-6 sm:px-7">
          <FormError message={publishError} />
        </div>
        <DialogFooter>
          <Button variant="secondary" onClick={() => setPublishOpen(false)} disabled={publishing}>
            Cancel
          </Button>
          <Button icon={ClipboardList} onClick={publish} disabled={publishing}>
            {publishing ? 'Publishing…' : 'Publish requirement'}
          </Button>
        </DialogFooter>
      </Dialog>
      <Dialog
        open={Boolean(closing)}
        onClose={() => !closeBusy && setClosing(null)}
        title="Close this requirement?"
        text="Sellers will no longer be able to send or revise offers against it."
      >
        <div className="px-6 sm:px-7">
          <FormError message={closeError} />
        </div>
        <DialogFooter>
          <Button variant="secondary" onClick={() => setClosing(null)} disabled={closeBusy}>
            Cancel
          </Button>
          <Button variant="danger" onClick={close} disabled={closeBusy}>
            {closeBusy ? 'Closing…' : 'Close requirement'}
          </Button>
        </DialogFooter>
      </Dialog>
      <Dialog
        open={Boolean(deciding)}
        onClose={() => setDeciding(null)}
        icon={decision?.icon}
        title={decision?.title}
        text={deciding && decision.text(deciding.offer)}
      >
        {deciding && (
          <DecisionForm
            key={`${deciding.mode}-${deciding.offer.id}`}
            mode={deciding.mode}
            offer={deciding.offer}
            onCancel={() => setDeciding(null)}
            onDone={(changed) => done(changed, messages[deciding.mode](changed))}
          />
        )}
      </Dialog>
    </>
  )
}
