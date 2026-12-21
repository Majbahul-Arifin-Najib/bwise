import { Scale } from 'lucide-react'
import { Link } from 'react-router'
import { formatBDT } from '../lib/numbers.js'
import { useLoad } from '../lib/useLoad.js'
import Dialog, { DialogFooter } from './Dialog.jsx'
import LoadState from './LoadState.jsx'
import { Badge, Button, TableHead } from './ui.jsx'

function Difference({ value }) {
  if (value === 0) return <span className="text-muted">Same price</span>
  const cheaper = value < 0
  return (
    <span className={cheaper ? 'font-medium text-green-700' : 'text-danger-text'}>
      {formatBDT(Math.abs(value))} {cheaper ? 'cheaper' : 'dearer'}
    </span>
  )
}

function Comparison({ product }) {
  const { data, error, retry } = useLoad(`/marketplace/${product.id}/compare`)
  if (!data) return <div className="px-6 pt-4 sm:px-7"><LoadState error={error} retry={retry} /></div>
  const cell = 'px-4 py-3 align-top'
  return (
    <div className="mt-5 overflow-x-auto px-6 sm:px-7">
      <table className="w-full min-w-[640px] text-sm">
        <TableHead columns={['Seller', 'Product', 'Unit price', 'Compared with this', 'Stock']} />
        <tbody>
          {data.offers.map((offer) => {
            const isThis = offer.id === product.id
            const isLowest = offer.stock !== 'Out of stock' && offer.price === data.lowest && data.offers.length > 1
            return (
              <tr key={offer.id} className={`border-b border-line ${isThis ? 'bg-action-soft' : ''}`}>
                <td className={cell}>
                  <Link to={`/sellers/${offer.seller.id}`} className="font-medium text-action hover:underline">
                    {offer.seller.name}
                  </Link>
                  <p className="text-[13px] text-muted">{offer.seller.area}</p>
                </td>
                <td className={cell}>
                  {offer.name}
                  {isThis && <p className="text-[13px] font-medium text-action">The product you chose</p>}
                </td>
                <td className={`${cell} whitespace-nowrap`}>
                  <span className="font-semibold">{formatBDT(offer.price)}</span>
                  <span className="text-[13px] text-muted"> / {offer.unit.toLowerCase()}</span>
                  {isLowest && (
                    <p className="mt-1 inline-block rounded-full bg-green-100 px-2 py-0.5 text-xs font-medium text-green-800">
                      Lowest price
                    </p>
                  )}
                </td>
                <td className={`${cell} whitespace-nowrap`}>{isThis ? '—' : <Difference value={offer.difference} />}</td>
                <td className={cell}>
                  <Badge status={offer.stock} />
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
      <p className="mt-3 text-[13px] text-muted">
        Products are compared when they have the same category, brand, unit and stated size. Check the details with the
        seller before you buy.
      </p>
    </div>
  )
}

/** The same product from every seller who lists it, cheapest first. */
export default function CompareDialog({ product, onClose }) {
  return (
    <Dialog
      open={Boolean(product)}
      onClose={onClose}
      icon={Scale}
      wide
      title="Compare prices"
      text={product && `${product.brand} · ${product.category} · per ${product.unit.toLowerCase()}`}
    >
      {product && <Comparison product={product} />}
      <DialogFooter>
        <Button variant="secondary" onClick={onClose}>
          Close
        </Button>
      </DialogFooter>
    </Dialog>
  )
}
