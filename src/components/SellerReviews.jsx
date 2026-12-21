// Member-3 (3.6): a seller's star reviews, and the form a project manager uses to review them.
import { useState } from 'react'
import { Star } from 'lucide-react'
import LoadState from './LoadState.jsx'
import { BestSellerBadge, RatingText, StarPicker, Stars } from './Stars.jsx'
import { FormError, TextArea } from './fields.jsx'
import { Button, Card } from './ui.jsx'
import { formatDate } from '../lib/dates.js'
import { useLoad } from '../lib/useLoad.js'
import { useStore } from '../store.jsx'

function ReviewForm({ path, mine, onSaved, onCancel }) {
  const { request } = useStore()
  const [rating, setRating] = useState(mine?.rating ?? 0)
  const [comment, setComment] = useState(mine?.comment ?? '')
  const [tried, setTried] = useState(false)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const save = async (event) => {
    event.preventDefault()
    setTried(true)
    if (!rating) return
    setSaving(true)
    setError('')
    try {
      onSaved(await request('PUT', `${path}/review`, { rating, comment: comment.trim() }))
    } catch (problem) {
      setError(problem.message)
      setSaving(false)
    }
  }

  return (
    <form noValidate onSubmit={save} className="grid gap-4 border-b border-line px-6 py-5">
      <StarPicker value={rating} onChange={setRating} error={tried && !rating ? 'Choose from 1 to 5 stars.' : ''} />
      <TextArea
        id="review-comment"
        label="Comment"
        hint="Optional. Quality, prices, delivery…"
        value={comment}
        maxLength={500}
        onChange={(event) => setComment(event.target.value)}
      />
      <FormError message={error} />
      <div className="flex flex-wrap justify-end gap-3">
        <Button variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" disabled={saving}>
          {saving ? 'Saving…' : mine ? 'Update review' : 'Post review'}
        </Button>
      </div>
    </form>
  )
}

export default function SellerReviews({ sellerId }) {
  const { request } = useStore()
  const path = `/sellers/${encodeURIComponent(sellerId)}`
  const { data, error, retry, setData } = useLoad(`${path}/reviews`)
  const [writing, setWriting] = useState(false)
  const [removeError, setRemoveError] = useState('')
  if (!data) return <LoadState error={error} retry={retry} />

  const remove = async () => {
    setRemoveError('')
    try {
      setData(await request('DELETE', `${path}/review`))
    } catch (problem) {
      setRemoveError(problem.message)
    }
  }

  return (
    <Card className="mt-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-line px-6 py-5">
        <div className="grid gap-1">
          <h2 className="flex flex-wrap items-center gap-2 text-lg font-semibold">
            Reviews {data.isBestSeller && <BestSellerBadge />}
          </h2>
          <RatingText average={data.average} count={data.count} />
          {data.rank && (
            <p className="text-[13px] text-muted">
              Ranked {data.rank} of {data.outOf} sellers of this kind.
            </p>
          )}
        </div>
        {data.canReview && !writing && (
          <div className="flex flex-wrap gap-2">
            {data.mine && (
              <Button variant="dangerOutline" onClick={remove}>
                Remove my review
              </Button>
            )}
            <Button icon={Star} onClick={() => setWriting(true)}>
              {data.mine ? 'Edit my review' : 'Write a review'}
            </Button>
          </div>
        )}
      </div>
      {removeError && (
        <p role="alert" className="px-6 pt-3 text-sm text-danger-text">
          {removeError}
        </p>
      )}
      {writing && (
        <ReviewForm
          path={path}
          mine={data.mine}
          onCancel={() => setWriting(false)}
          onSaved={(saved) => {
            setData(saved)
            setWriting(false)
          }}
        />
      )}
      {data.reviews.length ? (
        <ul className="divide-y divide-line">
          {data.reviews.map((review) => (
            <li key={review.id} className="grid gap-1 px-6 py-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[15px] font-semibold">
                  {review.reviewer}
                  {review.mine && <span className="font-normal text-muted"> (you)</span>}
                </span>
                <span className="text-[13px] text-muted">{formatDate(review.updatedAt)}</span>
              </div>
              <span className="flex items-center gap-2">
                <Stars value={review.rating} size={14} />
                <span className="sr-only">{review.rating} out of 5 stars</span>
              </span>
              {review.comment && <p className="text-sm break-words">{review.comment}</p>}
            </li>
          ))}
        </ul>
      ) : (
        <p className="px-6 py-8 text-center text-sm text-muted">
          No reviews yet.{data.canReview && ' Be the first to rate this seller.'}
        </p>
      )}
    </Card>
  )
}
