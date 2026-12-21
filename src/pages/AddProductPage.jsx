import { Eye, Package, Store, Tag, TriangleAlert } from 'lucide-react'
import { useNavigate } from 'react-router'
import ProductForm from '../components/ProductForm.jsx'
import { Badge, Card, PageHeader, TipList } from '../components/ui.jsx'
import { CATEGORY_STYLES } from '../data/options.js'
import { formatBDT, parseNumber } from '../lib/numbers.js'
import { EMPTY_PRODUCT, stockText } from '../lib/records.js'
import { useStore } from '../store.jsx'

const TIPS = [
  {
    icon: Package,
    title: 'Use the unit buyers order in',
    text: 'Bag for cement, ton for rod, piece for bricks, cft for sand and stone. This also helps BuildWise match your product to project estimates.',
  },
  {
    icon: Tag,
    title: 'Keep prices current',
    text: 'Update the price when the market rate changes. Buyers see the new price right away.',
  },
  {
    icon: TriangleAlert,
    title: 'Out of stock for now?',
    text: 'Set stock to Out of stock instead of removing the product.',
  },
]

function BuyerPreview({ values, account }) {
  const Icon = CATEGORY_STYLES[values.category]?.Icon ?? Package
  const quantity = values.quantity.trim() ? parseNumber(values.quantity) : null
  return (
    <Card className="p-6">
      <h2 className="flex items-center gap-2 text-lg font-semibold">
        <Eye size={18} className="text-action" aria-hidden="true" /> Buyer preview
      </h2>
      <p className="mt-2 mb-4 text-sm text-muted">
        This is how other users will see your product. It updates as you fill in the form.
      </p>
      <div className="overflow-hidden rounded-xl border border-line">
        <div className="flex h-40 items-center justify-center bg-[#eef2f6] text-slate-500">
          <Icon size={56} strokeWidth={1.5} aria-hidden="true" />
        </div>
        <div className="p-5">
          <p className="text-[13px] break-words text-muted">
            {values.category || 'Category'} · {values.brand.trim() || 'Brand'}
          </p>
          <p className="mt-2 text-[17px] font-semibold break-words">{values.name.trim() || 'Your product name'}</p>
          <p className="mt-2 text-2xl font-bold break-words">
            {formatBDT(parseNumber(values.price) || 0)}{' '}
            <span className="text-sm font-normal text-muted">/ {values.unit.toLowerCase() || 'unit'}</span>
          </p>
          <p className="mt-2 flex flex-wrap items-center gap-2 text-[13px] text-muted">
            <Badge status={values.stock} /> {stockText({ ...values, quantity })}
          </p>
          <p className="mt-4 flex items-center gap-2 border-t border-line pt-3 text-sm">
            <Store size={16} aria-hidden="true" /> {account.name} · {account.area}
          </p>
          <p className="mt-2 text-[13px] text-muted">Price updated just now</p>
        </div>
      </div>
    </Card>
  )
}

export default function AddProductPage() {
  const { account, addProduct } = useStore()
  const navigate = useNavigate()

  return (
    <>
      <PageHeader
        crumbs={[{ label: 'My Products', to: '/products' }, { label: 'Add Product' }]}
        title="Add New Product"
        subtitle="Fill in the product details. Once added, the product and its unit price are visible to all BuildWise users."
      />
      <ProductForm
        initial={EMPTY_PRODUCT}
        onSubmit={async (form) => {
          await addProduct(form)
          navigate('/products')
        }}
        submitLabel="Add Product"
        footerNote="* Required fields"
        priceHint="Price for one unit, in Taka."
        quantityHint={() => 'Optional. Shown to buyers as the amount available.'}
        renderAside={(values) => (
          <>
            <BuyerPreview values={values} account={account} />
            <TipList title="Tips for a good listing" tips={TIPS} />
          </>
        )}
      />
    </>
  )
}
