import { formatBDT } from './numbers.js'

const TONES = {
  pending: 'bg-blue-100 text-blue-700',
  countered: 'bg-amber-100 text-yellow-800',
  accepted: 'bg-green-100 text-green-800',
  rejected: 'bg-red-100 text-red-700',
  withdrawn: 'bg-gray-200 text-gray-700',
  expired: 'bg-gray-200 text-gray-700',
  confirmed: 'bg-blue-100 text-blue-700',
  delivered: 'bg-amber-100 text-yellow-800',
  completed: 'bg-green-100 text-green-800',
}

/** How an offer's status reads to each side. An open offer past its date reads as expired. */
export function offerStatus(offer, role) {
  if (offer.expired) return { label: 'Expired', tone: TONES.expired }
  const labels = {
    pending: role === 'seller' ? 'Waiting for the buyer' : 'Waiting for you',
    countered: role === 'seller' ? 'Counter offer received' : 'Counter offer sent',
    accepted: 'Accepted',
    rejected: 'Rejected',
    withdrawn: 'Withdrawn',
  }
  return { label: labels[offer.status], tone: TONES[offer.status] }
}

export const ORDER_STEPS = ['confirmed', 'delivered', 'completed']
export const orderTone = (status) => TONES[status]
export const capitalise = (word) => word[0].toUpperCase() + word.slice(1)

/** The offer's total against the marketplace's expected cost for the same items. */
export function comparison({ low, high, offered, pricedItems, unpricedItems }) {
  if (!pricedItems) return { text: 'No marketplace price to compare with', tone: 'text-muted' }
  const extra = unpricedItems ? ` (${pricedItems} of ${pricedItems + unpricedItems} items compared)` : ''
  if (offered < low)
    return { text: `${formatBDT(low - offered)} below the expected cost${extra}`, tone: 'text-green-700', good: true }
  if (offered > high)
    return { text: `${formatBDT(offered - high)} above the expected cost${extra}`, tone: 'text-danger-text' }
  return { text: `Within the expected cost range${extra}`, tone: 'text-ink' }
}

