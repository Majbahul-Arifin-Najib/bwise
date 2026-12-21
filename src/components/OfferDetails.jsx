import { CircleCheck } from 'lucide-react'
import { formatDate, formatDateTime, plural } from '../lib/dates.js'
import { formatBDT, formatNumber } from '../lib/numbers.js'
import { ORDER_STEPS, capitalise, comparison } from '../lib/offers.js'
import { TableHead } from './ui.jsx'

const range = (low, high) => (low === high ? formatBDT(low) : `${formatBDT(low)} – ${formatBDT(high)}`)

/** Confirmed, delivered, completed, with the date each was reached. */
export function OrderSteps({ order }) {
  const reached = ORDER_STEPS.indexOf(order.status)
  const dates = { confirmed: order.createdAt, delivered: order.deliveredAt, completed: order.completedAt }
  return (
    <ol className="flex flex-wrap gap-x-2 gap-y-2" aria-label={`Order ${order.code} progress`}>
      {ORDER_STEPS.map((step, index) => {
        const done = index <= reached
        return (
          <li key={step} className="flex items-center gap-2">
            {index > 0 && <span className={`h-px w-6 ${done ? 'bg-green-600' : 'bg-line'}`} aria-hidden="true" />}
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-[13px] font-medium ${
                done ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-muted'
              }`}
            >
              {done && <CircleCheck size={14} aria-hidden="true" />}
              {capitalise(step)}
              {done && dates[step] && <span className="font-normal">· {formatDate(dates[step])}</span>}
              <span className="sr-only">{done ? ' (done)' : ' (not yet)'}</span>
            </span>
          </li>
        )
      })}
    </ol>
  )
}

/** The items, terms and comparison of one offer. */
export default function OfferDetails({ offer }) {
  const compared = comparison(offer.expected)
  const cell = 'px-6 py-3 align-top'
  return (
    <div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] text-sm">
          <TableHead columns={['Item', 'Quantity', 'Offered unit price', 'Marketplace unit price', 'Line total']} />
          <tbody>
            {offer.items.map((item) => {
              const cheaper = item.expected && item.unitPrice < item.expected.low
              const dearer = item.expected && item.unitPrice > item.expected.high
              return (
                <tr key={item.id} className="border-b border-line">
                  <td className={`${cell} font-medium`}>{item.name}</td>
                  <td className={`${cell} whitespace-nowrap`}>
                    {formatNumber(item.quantity)} {item.unit}
                  </td>
                  <td className={`${cell} whitespace-nowrap`}>
                    <span className={`font-semibold ${cheaper ? 'text-green-700' : dearer ? 'text-danger-text' : ''}`}>
                      {formatBDT(item.unitPrice)}
                    </span>
                  </td>
                  <td className={`${cell} whitespace-nowrap text-muted`}>
                    {item.expected ? range(item.expected.low, item.expected.high) : 'No price listed'}
                  </td>
                  <td className={`${cell} whitespace-nowrap font-semibold`}>{formatBDT(item.total)}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <dl className="grid gap-x-6 gap-y-4 px-6 py-5 text-sm sm:grid-cols-2 xl:grid-cols-4">
        <div>
          <dt className="text-[13px] text-muted">Offer total</dt>
          <dd className="mt-1 text-lg font-bold">{formatBDT(offer.total)}</dd>
        </div>
        <div>
          <dt className="text-[13px] text-muted">Compared with marketplace prices</dt>
          <dd className={`mt-1 font-medium ${compared.tone}`}>{compared.text}</dd>
          {offer.expected.pricedItems > 0 && (
            <dd className="text-[13px] text-muted">Expected {range(offer.expected.low, offer.expected.high)}</dd>
          )}
        </div>
        <div>
          <dt className="text-[13px] text-muted">Delivery</dt>
          <dd className="mt-1 font-medium">Within {plural(offer.deliveryDays, 'day')}</dd>
        </div>
        <div>
          <dt className="text-[13px] text-muted">Valid until</dt>
          <dd className={`mt-1 font-medium ${offer.expired ? 'text-danger-text' : ''}`}>
            {formatDate(offer.validUntil)}
            {offer.expired && ' (expired)'}
          </dd>
        </div>
      </dl>
      {(offer.note || offer.counterTotal || offer.decisionNote) && (
        <div className="grid gap-3 border-t border-line px-6 py-4 text-sm">
          {offer.note && (
            <p>
              <span className="text-muted">Seller's note: </span>
              {offer.note}
            </p>
          )}
          {offer.counterTotal !== null && (
            <p>
              <span className="text-muted">Counter offer: </span>
              <span className="font-semibold">{formatBDT(offer.counterTotal)}</span>
              {offer.counterNote && ` · “${offer.counterNote}”`}
            </p>
          )}
          {offer.decisionNote && (
            <p>
              <span className="text-muted">Reason given: </span>
              {offer.decisionNote}
            </p>
          )}
        </div>
      )}
      <p className="border-t border-line px-6 py-3 text-[13px] text-muted">
        Sent {formatDateTime(offer.createdAt)}
        {offer.updatedAt !== offer.createdAt && ` · last changed ${formatDateTime(offer.updatedAt)}`}
      </p>
    </div>
  )
}
