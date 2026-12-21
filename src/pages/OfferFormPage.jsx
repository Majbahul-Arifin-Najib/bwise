import { useState } from 'react'
import { MapPin, Send } from 'lucide-react'
import { Navigate, useNavigate, useParams } from 'react-router'
import { DateInput, FormError, TextArea, TextInput } from '../components/fields.jsx'
import LoadState from '../components/LoadState.jsx'
import { Button, Card, PageHeader, TableHead, WithSidebar } from '../components/ui.jsx'
import { formatDate, parseDMY, toDMY, todayISO } from '../lib/dates.js'
import { formatBDT, formatNumber, parseNumber, tidyNumber } from '../lib/numbers.js'
import { comparison } from '../lib/offers.js'
import { useLoad } from '../lib/useLoad.js'
import { useStore } from '../store.jsx'

const MAX_DAYS = 365
const MAX_VALIDITY_DAYS = 180
const range = (low, high) => (low === high ? formatBDT(low) : `${formatBDT(low)} – ${formatBDT(high)}`)
const money = (value) => Math.round(value * 100) / 100

function addDays(iso, days) {
  const date = new Date(`${iso}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + days)
  return date.toISOString().slice(0, 10)
}

function initialValues(requirement, offer) {
  const prices = Object.fromEntries((offer?.items ?? []).map((item) => [item.requirementItemId, item.unitPrice]))
  return {
    included: Object.fromEntries(requirement.items.map((item) => [item.id, offer ? item.id in prices : true])),
    prices: Object.fromEntries(
      requirement.items.map((item) => [item.id, item.id in prices ? formatNumber(prices[item.id]) : '']),
    ),
    deliveryDays: offer ? String(offer.deliveryDays) : '',
    validUntil: toDMY(offer && !offer.expired ? offer.validUntil : addDays(todayISO(), 14)),
    note: offer?.note ?? '',
  }
}

function validate(values, items) {
  const errors = {}
  const chosen = items.filter((item) => values.included[item.id])
  if (!chosen.length) errors.items = 'Choose at least one item you can supply.'
  for (const item of chosen) {
    const price = parseNumber(values.prices[item.id])
    if (!values.prices[item.id].trim()) errors[`price-${item.id}`] = 'Enter a unit price.'
    else if (!(price > 0)) errors[`price-${item.id}`] = 'Enter a price greater than 0.'
  }
  const days = Number(values.deliveryDays)
  if (!values.deliveryDays.trim()) errors.deliveryDays = 'Enter the delivery time.'
  else if (!/^\d+$/.test(values.deliveryDays.trim()) || days < 1 || days > MAX_DAYS)
    errors.deliveryDays = `Enter a whole number of days, 1 to ${MAX_DAYS}.`
  const until = parseDMY(values.validUntil)
  if (!until) errors.validUntil = 'Enter a date as DD/MM/YYYY.'
  else if (until < todayISO()) errors.validUntil = 'Choose today or a later date.'
  else if (until > addDays(todayISO(), MAX_VALIDITY_DAYS)) errors.validUntil = `Choose a date within ${MAX_VALIDITY_DAYS} days.`
  if (values.note.trim().length > 500) errors.note = 'Note must be 500 characters or fewer.'
  return errors
}

function OfferForm({ form }) {
  const { request } = useStore()
  const navigate = useNavigate()
  const { requirement, openOffer } = form
  const items = requirement.items
  const [values, setValues] = useState(() => initialValues(requirement, openOffer))
  const [submitted, setSubmitted] = useState(false)
  const [serverErrors, setServerErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)
  const errors = { ...serverErrors, ...validate(values, items) }
  const shown = (name) => (submitted ? errors[name] : serverErrors[name])

  const update = (change) => {
    setValues((prev) => ({ ...prev, ...change }))
    setServerErrors({})
  }
  const setPrice = (id, text) => update({ prices: { ...values.prices, [id]: text } })

  const chosen = items.filter((item) => values.included[item.id])
  const lines = chosen.map((item) => {
    const price = parseNumber(values.prices[item.id])
    return { item, price, total: price > 0 ? money(item.quantity * price) : 0 }
  })
  const total = lines.reduce((sum, line) => sum + line.total, 0)
  const priced = lines.filter((line) => line.item.expected && line.price > 0)
  const compared = comparison({
    low: priced.reduce((sum, l) => sum + money(l.item.quantity * l.item.expected.low), 0),
    high: priced.reduce((sum, l) => sum + money(l.item.quantity * l.item.expected.high), 0),
    offered: priced.reduce((sum, l) => sum + l.total, 0),
    pricedItems: priced.length,
    unpricedItems: lines.length - priced.length,
  })

  const submit = async (event) => {
    event.preventDefault()
    setSubmitted(true)
    if (Object.keys(validate(values, items)).length || saving) return
    setSaving(true)
    setFormError('')
    const body = {
      items: chosen.map((item) => ({ itemId: item.id, unitPrice: parseNumber(values.prices[item.id]) })),
      deliveryDays: Number(values.deliveryDays),
      validUntil: parseDMY(values.validUntil),
      note: values.note,
    }
    try {
      if (openOffer) await request('PUT', `/offers/${openOffer.id}`, body)
      else await request('POST', `/requirements/${requirement.id}/offers`, body)
      navigate('/orders', { state: { notice: `Your offer for “${requirement.title}” was ${openOffer ? 'revised' : 'sent'}.` } })
    } catch (problem) {
      setFormError(problem.message)
      const fields = {}
      for (const [key, message] of Object.entries(problem.fields ?? {})) {
        const match = /^items\.(\d+)\./.exec(key)
        fields[match ? `price-${chosen[match[1]]?.id}` : key] = message
      }
      setServerErrors(fields)
    } finally {
      setSaving(false)
    }
  }

  const cell = 'px-4 py-3 align-top first:pl-6 last:pr-6'
  return (
    <form onSubmit={submit} noValidate>
      <WithSidebar
        aside={
          <Card className="p-6 xl:sticky xl:top-6">
            <h2 className="text-lg font-semibold">Offer summary</h2>
            <dl className="mt-4 grid gap-4 text-sm">
              <div>
                <dt className="text-muted">Items</dt>
                <dd className="font-medium">
                  {chosen.length} of {items.length}
                </dd>
              </div>
              <div>
                <dt className="text-muted">Total</dt>
                <dd className="text-2xl font-bold">{formatBDT(money(total))}</dd>
              </div>
              <div>
                <dt className="text-muted">Compared with marketplace prices</dt>
                <dd className={`font-medium ${compared.tone}`}>{compared.text}</dd>
              </div>
            </dl>
            <p className="mt-4 text-[13px] text-muted">
              The buyer sees this comparison too. They can accept, reject or counter your offer.
            </p>
            <div className="mt-6 grid gap-3">
              <FormError message={formError} />
              <Button type="submit" icon={Send} disabled={saving}>
                {saving ? 'Sending…' : openOffer ? 'Send Revised Offer' : 'Send Offer'}
              </Button>
              <Button variant="secondary" to="/requirements">
                Cancel
              </Button>
            </div>
          </Card>
        }
      >
        <div className="grid grid-cols-1 gap-6">
          {openOffer?.status === 'countered' && (
            <p className="rounded-xl border border-amber-200 bg-amber-50 px-5 py-4 text-sm text-yellow-900">
              The buyer proposed <span className="font-semibold">{formatBDT(openOffer.counterTotal)}</span>
              {openOffer.counterNote && ` (“${openOffer.counterNote}”)`}. Sending a revised offer replaces that counter
              offer. To accept it instead, go to Orders & Offers.
            </p>
          )}
          <Card>
            <div className="px-6 py-4">
              <h2 className="text-lg font-semibold">Items you can supply</h2>
              <p className="mt-1 text-sm text-muted">
                Tick the items you can supply in full and enter your price for one unit.
              </p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[820px] text-sm">
                <TableHead columns={['Supply', 'Item', 'Quantity', 'Marketplace price', 'Your unit price', 'Line total']} />
                <tbody>
                  {items.map((item) => {
                    const included = values.included[item.id]
                    const price = parseNumber(values.prices[item.id])
                    const error = shown(`price-${item.id}`)
                    return (
                      <tr key={item.id} className={`border-b border-line ${included ? '' : 'bg-gray-50 text-muted'}`}>
                        <td className={cell}>
                          <input
                            type="checkbox"
                            checked={included}
                            aria-label={`Supply ${item.name}`}
                            onChange={(event) => update({ included: { ...values.included, [item.id]: event.target.checked } })}
                            className="mt-3 size-4 accent-[#cc4a12]"
                          />
                        </td>
                        <td className={`${cell} pt-5 font-medium`}>{item.name}</td>
                        <td className={`${cell} pt-5 whitespace-nowrap`}>
                          {formatNumber(item.quantity)} {item.unit}
                        </td>
                        <td className={`${cell} pt-5 whitespace-nowrap`}>
                          {item.expected ? (
                            <>
                              {range(item.expected.low, item.expected.high)}
                              <p className="text-[13px] text-muted">per {item.unit}</p>
                            </>
                          ) : (
                            <span className="text-muted">No price listed</span>
                          )}
                        </td>
                        <td className={`${cell} w-48`}>
                          <div className="relative">
                            <span className="pointer-events-none absolute inset-y-0 left-3 flex items-center text-xs text-muted">BDT</span>
                            <input
                              inputMode="decimal"
                              aria-label={`Unit price for ${item.name}`}
                              disabled={!included}
                              value={values.prices[item.id]}
                              onChange={(event) => setPrice(item.id, event.target.value)}
                              onBlur={(event) => setPrice(item.id, tidyNumber(event.target.value))}
                              aria-invalid={Boolean(error)}
                              aria-describedby={error ? `price-${item.id}-error` : undefined}
                              className={`h-11 w-full rounded-lg border bg-white pr-3 pl-11 outline-none focus:ring-2 disabled:bg-gray-100 ${
                                error ? 'border-danger focus:ring-danger/30' : 'border-line focus:border-action focus:ring-action/30'
                              }`}
                            />
                          </div>
                          {error && included && (
                            <p id={`price-${item.id}-error`} className="mt-1 text-[13px] text-danger-text">
                              {error}
                            </p>
                          )}
                        </td>
                        <td className={`${cell} pt-5 font-semibold whitespace-nowrap`}>
                          {included && price > 0 ? formatBDT(money(item.quantity * price)) : '—'}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
            {shown('items') && (
              <p role="alert" className="px-6 py-3 text-[13px] text-danger-text">
                {shown('items')}
              </p>
            )}
          </Card>
          <Card className="grid gap-6 p-6 md:grid-cols-2">
            <TextInput
              id="deliveryDays"
              name="deliveryDays"
              label="Delivery time (days)"
              required
              inputMode="numeric"
              value={values.deliveryDays}
              error={shown('deliveryDays')}
              hint="How many days after the order you can deliver."
              onChange={(event) => update({ deliveryDays: event.target.value })}
            />
            <DateInput
              id="validUntil"
              name="validUntil"
              label="Offer valid until"
              required
              value={values.validUntil}
              error={shown('validUntil')}
              hint={`Up to ${MAX_VALIDITY_DAYS} days from today.`}
              setValue={(value) => update({ validUntil: value })}
              onChange={(event) => update({ validUntil: event.target.value })}
            />
            <div className="md:col-span-2">
              <TextArea
                id="note"
                name="note"
                label="Note to the buyer (optional)"
                maxLength={500}
                value={values.note}
                error={shown('note')}
                placeholder="For example: price includes delivery to the site"
                onChange={(event) => update({ note: event.target.value })}
              />
            </div>
          </Card>
        </div>
      </WithSidebar>
    </form>
  )
}

export default function OfferFormPage() {
  const { id } = useParams()
  const { data, error, retry } = useLoad(`/requirements/${encodeURIComponent(id)}/offer`)
  if (!/^\d+$/.test(id)) return <Navigate to="/requirements" replace />
  const requirement = data?.requirement
  return (
    <>
      <PageHeader
        crumbs={[{ label: 'Open requirements', to: '/requirements' }, { label: requirement?.title ?? 'Offer' }]}
        title={data?.openOffer ? 'Revise your offer' : 'Send a price offer'}
        subtitle={
          requirement && (
            <div className="flex flex-wrap gap-x-5 gap-y-1 text-[15px]">
              <span>
                {requirement.project} · {requirement.manager}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <MapPin size={16} aria-hidden="true" /> {requirement.area}
              </span>
              <span>Published {formatDate(requirement.publishedAt)}</span>
            </div>
          )
        }
      />
      {data ? <OfferForm form={data} /> : <LoadState error={error} retry={retry} />}
    </>
  )
}
