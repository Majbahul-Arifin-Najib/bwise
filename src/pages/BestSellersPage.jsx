// Member-3 (3.6): sellers of each kind ranked by their reviews.
import { Award, MapPin, Navigation } from 'lucide-react'
import { Link } from 'react-router'
import LoadState from '../components/LoadState.jsx'
import { BestSellerBadge, RatingText } from '../components/Stars.jsx'
import { Button, Card, PageHeader } from '../components/ui.jsx'
import { plural } from '../lib/dates.js'
import { formatBDT } from '../lib/numbers.js'
import { useLoad } from '../lib/useLoad.js'

export function RankingList({ sellers, compact }) {
  return (
    <ol className="divide-y divide-line">
      {sellers.map((seller) => (
        <li key={seller.id} className={`flex items-start gap-4 px-5 ${compact ? 'py-3' : 'py-4'}`}>
          <span
            className={`flex size-8 shrink-0 items-center justify-center rounded-full text-sm font-bold ${
              seller.isBestSeller ? 'bg-amber-400 text-white' : 'bg-gray-100 text-muted'
            }`}
          >
            {seller.rank}
          </span>
          <span className="grid min-w-0 flex-1 gap-1">
            <span className="flex flex-wrap items-center gap-2">
              <Link to={`/sellers/${seller.id}`} className="text-[15px] font-semibold hover:underline">
                {seller.name}
              </Link>
              {seller.isBestSeller && <BestSellerBadge />}
            </span>
            <RatingText average={seller.average} count={seller.reviewCount} size={14} />
            {!compact && (
              <span className="flex flex-wrap gap-x-4 text-[13px] text-muted">
                <span className="inline-flex items-center gap-1">
                  <MapPin size={13} aria-hidden="true" /> {seller.area}
                </span>
                <span>
                  {plural(seller.completedOrders, 'completed order')}
                  {seller.completedOrders > 0 && ` · ${formatBDT(seller.sales)}`}
                </span>
              </span>
            )}
          </span>
        </li>
      ))}
    </ol>
  )
}

export default function BestSellersPage() {
  const { data, error, retry } = useLoad('/best-sellers')
  return (
    <>
      <PageHeader
        title="Best sellers"
        subtitle="Sellers ranked by the stars project managers gave them, then by number of reviews and completed orders."
        actions={
          <Button variant="secondary" icon={Navigation} to="/nearby">
            Nearby sellers
          </Button>
        }
      />
      {!data && <LoadState error={error} retry={retry} />}
      <div className="grid items-start gap-6 lg:grid-cols-2">
        {data?.map((category) => (
          <Card key={category.type}>
            <h2 className="flex items-center gap-2 border-b border-line px-5 py-4 text-lg font-semibold">
              <Award size={20} className="text-amber-500" aria-hidden="true" /> {category.label} sellers
            </h2>
            {category.sellers.length ? (
              <RankingList sellers={category.sellers} />
            ) : (
              <p className="px-5 py-10 text-center text-sm text-muted">No sellers of this kind yet.</p>
            )}
          </Card>
        ))}
      </div>
    </>
  )
}
