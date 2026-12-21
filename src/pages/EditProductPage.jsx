import { useState } from 'react'
import { History, Trash2, TrendingDown, TrendingUp } from 'lucide-react'
import { Navigate, useNavigate, useParams, useSearchParams } from 'react-router'
import ProductForm from '../components/ProductForm.jsx'
import RemoveProductDialog from '../components/RemoveProductDialog.jsx'
import { Button, Card, DangerCard, PageHeader } from '../components/ui.jsx'
import { formatDateTime } from '../lib/dates.js'
import { formatBDT, parseNumber } from '../lib/numbers.js'
import { productToForm, stockText } from '../lib/records.js'
import { useStore } from '../store.jsx'

function PriceChange({ price, previous }) {
  const chip = 'inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[13px] font-medium whitespace-nowrap'
  if (!previous) return <span className={`${chip} bg-gray-100`}>First listed</span>
  const difference = price - previous.price
  const Icon = difference > 0 ? TrendingUp : TrendingDown
  return (
    <span className={`${chip} ${difference > 0 ? 'bg-action-soft text-action' : 'bg-green-100 text-green-800'}`}>
      <Icon size={14} aria-hidden="true" />
      {difference > 0 ? '+' : '−'} {formatBDT(Math.abs(difference))}
    </span>
  )
}

function PriceHistory({ product }) {
  return (
    <Card>
      <div className="flex items-center justify-between border-b border-line px-6 py-4">
        <h2 className="flex items-center gap-2 text-lg font-semibold">
          <History size={18} aria-hidden="true" /> Price history
        </h2>
        <span className="text-sm text-muted">per {product.unit.toLowerCase()}</span>
      </div>
      <ul className="px-6 py-2">
        {product.priceHistory.map(({ price, at }, index, all) => (
          <li key={index} className="flex items-center justify-between gap-4 border-b border-line py-4 last:border-0">
            <div>
              <p className="flex items-center gap-2 font-semibold">
                {formatBDT(price)}
                {index === 0 && (
                  <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium">Current</span>
                )}
              </p>
              <p className="text-[13px] text-muted">{formatDateTime(at)}</p>
            </div>
            <PriceChange price={price} previous={all[index + 1]} />
          </li>
        ))}
      </ul>
    </Card>
  )
}

const quantityHint = (values) => {
  const quantity = values.quantity.trim() ? parseNumber(values.quantity) : null
  return `Shown to buyers as "${stockText({ ...values, quantity })}".`
}

export default function EditProductPage() {
  const { id } = useParams()
  const [searchParams] = useSearchParams()
  const { products, saveProduct, removeProduct } = useStore()
  const navigate = useNavigate()
  const [removing, setRemoving] = useState(null)

  const product = products.find((p) => p.id === id)
  if (!product) return <Navigate to="/products" replace />

  return (
    <>
      <PageHeader
        crumbs={[{ label: 'My Products', to: '/products' }, { label: product.name }, { label: 'Edit' }]}
        title="Edit Product"
        badge={product.stock}
        subtitle="Changes are visible to all buyers as soon as you save."
      />
      <ProductForm
        key={id}
        initial={productToForm(product)}
        onSubmit={async (form) => {
          await saveProduct(product, form)
          navigate('/products')
        }}
        submitLabel="Save Changes"
        footerNote={`Last updated ${formatDateTime(product.updatedAt)}`}
        priceHint="Buyers will see the new price right away."
        quantityHint={quantityHint}
        focusPrice={searchParams.get('focus') === 'price'}
        renderAside={() => (
          <>
            <PriceHistory product={product} />
            <DangerCard
              title="Remove this product"
              text="It will be removed from your shop and buyers will no longer see it. If you will sell it again later, set stock to Out of stock instead."
              action={
                <Button variant="dangerOutline" icon={Trash2} onClick={() => setRemoving(product)}>
                  Remove Product
                </Button>
              }
            />
          </>
        )}
      />
      <RemoveProductDialog
        product={removing}
        onClose={() => setRemoving(null)}
        onConfirm={async () => {
          await removeProduct(id)
          navigate('/products')
        }}
      />
    </>
  )
}
