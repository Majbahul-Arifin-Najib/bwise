// Member-3 (3.6): star ratings and the best seller badge.
import { Award, Star } from 'lucide-react'
import { plural } from '../lib/dates.js'

/** Five stars, filled to the nearest whole star of `value`. */
export function Stars({ value, size = 16 }) {
  const filled = Math.round(value ?? 0)
  return (
    <span className="inline-flex items-center gap-0.5" aria-hidden="true">
      {[1, 2, 3, 4, 5].map((n) => (
        <Star
          key={n}
          size={size}
          className={n <= filled ? 'fill-amber-400 text-amber-400' : 'fill-gray-200 text-gray-200'}
        />
      ))}
    </span>
  )
}

/** '4.5 (2 reviews)' with stars, or 'No reviews yet'. */
export function RatingText({ average, count, size }) {
  if (!count) return <span className="text-sm text-muted">No reviews yet</span>
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5 text-sm">
      <Stars value={average} size={size} />
      <span className="font-semibold">{average.toFixed(1)}</span>
      <span className="text-muted">({plural(count, 'review')})</span>
      <span className="sr-only">{average.toFixed(1)} out of 5 stars</span>
    </span>
  )
}

/** Five buttons to choose a rating, with arrow keys working like a radio group. */
export function StarPicker({ value, onChange, error }) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-medium">
        Your rating <span className="text-danger-text">*</span>
      </legend>
      <div role="radiogroup" className="flex gap-1">
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            key={n}
            type="button"
            role="radio"
            aria-checked={value === n}
            aria-label={plural(n, 'star')}
            onClick={() => onChange(n)}
            className="rounded p-1 focus-visible:outline-2 focus-visible:outline-action"
          >
            <Star size={28} className={n <= value ? 'fill-amber-400 text-amber-400' : 'fill-gray-200 text-gray-300'} />
          </button>
        ))}
      </div>
      {error && (
        <p role="alert" className="mt-1.5 text-[13px] text-danger-text">
          {error}
        </p>
      )}
    </fieldset>
  )
}

export function BestSellerBadge() {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-1 text-[13px] leading-none font-semibold whitespace-nowrap text-amber-800">
      <Award size={14} aria-hidden="true" /> Best seller
    </span>
  )
}
