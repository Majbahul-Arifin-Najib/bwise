import { useState } from 'react'
import { CircleCheck, Eye, Package, Pencil, Plus, Tag, Trash2, TriangleAlert } from 'lucide-react'
import { Link } from 'react-router'
import { FilterSelect, SearchInput } from '../components/fields.jsx'
import RemoveProductDialog from '../components/RemoveProductDialog.jsx'
import { Badge, Button, Card, FilterTabs, IconBox, PAGE_SIZE, PageHeader, Pagination, StatCard, TableHead } from '../components/ui.jsx'
import { categoriesFor, CATEGORY_STYLES, STOCK_LEVELS } from '../data/options.js'
import { daysBetween, formatDate, formatDateTime, formatTime, isToday, todayISO } from '../lib/dates.js'
import { formatBDT } from '../lib/numbers.js'
import { stockText } from '../lib/records.js'
import { useStore } from '../store.jsx'

const priceDate = (product) => product.priceHistory[0].at

const SORTS = {
  'Recently updated': (a, b) => priceDate(b).localeCompare(priceDate(a)),
  'Price: low to high': (a, b) => a.price - b.price,
  'Price: high to low': (a, b) => b.price - a.price,
  'Name: A to Z': (a, b) => a.name.localeCompare(b.name),
}
const ALL_CATEGORIES = 'All categories'

const lastUpdateText = (at) => (isToday(at) ? `today, ${formatTime(at)}` : formatDateTime(at))

function ProductRow({ product, onRemove }) {
  const { Icon, tone } = CATEGORY_STYLES[product.category]
  const updatedAt = priceDate(product)
  const editPath = `/products/${product.id}/edit`
  const cell = 'px-6 py-4'
  return (
    <tr className="border-b border-line">
      <td className={cell}>
        <div className="flex items-center gap-4">
          <IconBox icon={Icon} tone={tone} />
          <div>
            <p className="text-[15px] font-semibold">{product.name}</p>
            <p className="text-[13px] text-muted">{product.id}</p>
          </div>
        </div>
      </td>
      <td className={cell}>{product.category}</td>
      <td className={cell}>{product.brand}</td>
      <td className={cell}>{product.unit}</td>
      <td className={`${cell} whitespace-nowrap`}>
        <p className="text-[15px] font-semibold">{formatBDT(product.price)}</p>
        <p className="text-[13px] text-muted">
          Updated {isToday(updatedAt) ? 'today' : formatDate(updatedAt)}
        </p>
      </td>
      <td className={`${cell} whitespace-nowrap`}>
        <Badge status={product.stock} />
        <p className="mt-1 text-[13px] text-muted">{stockText(product)}</p>
      </td>
      <td className={cell}>
        <div className="flex items-center justify-end gap-2">
          <Link
            to={`${editPath}?focus=price`}
            className="inline-flex h-9 items-center gap-2 rounded-lg bg-action-soft px-3 text-sm font-semibold whitespace-nowrap text-action hover:bg-orange-100"
          >
            <Tag size={16} aria-hidden="true" /> Update price
            <span className="sr-only"> of {product.name}</span>
          </Link>
          <Link to={editPath} aria-label={`Edit ${product.name}`} className="rounded-lg border border-line p-2 hover:bg-gray-50">
            <Pencil size={18} aria-hidden="true" />
          </Link>
          <button
            type="button"
            onClick={() => onRemove(product)}
            aria-label={`Remove ${product.name}`}
            className="rounded-lg border border-red-200 p-2 text-danger hover:bg-red-50"
          >
            <Trash2 size={18} aria-hidden="true" />
          </button>
        </div>
      </td>
    </tr>
  )
}

export default function ProductsPage() {
  const { account, products, removeProduct } = useStore()
  const [filters, setFilters] = useState({
    tab: 'All',
    search: '',
    category: ALL_CATEGORIES,
    sort: 'Recently updated',
  })
  const [page, setPage] = useState(1)
  const [removing, setRemoving] = useState(null)

  const setFilter = (name) => (value) => {
    setFilters((prev) => ({ ...prev, [name]: value }))
    setPage(1)
  }

  const query = filters.search.trim().toLowerCase()
  const filtered = products
    .filter(
      (p) =>
        (filters.tab === 'All' || p.stock === filters.tab) &&
        (filters.category === ALL_CATEGORIES || p.category === filters.category) &&
        `${p.name} ${p.brand}`.toLowerCase().includes(query),
    )
    .sort(SORTS[filters.sort])
  // Removing the last row of the last page must not leave an empty page.
  const currentPage = Math.min(page, Math.max(1, Math.ceil(filtered.length / PAGE_SIZE)))
  const visible = filtered.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE)

  const countOf = (stock) => products.filter((p) => p.stock === stock).length
  const low = countOf('Low stock')
  const out = countOf('Out of stock')
  const categoryCount = new Set(products.map((p) => p.category)).size
  const updatedThisWeek = products.filter((p) => daysBetween(priceDate(p), todayISO()) < 7).length
  const lastUpdate = products.map(priceDate).sort().at(-1)

  return (
    <>
      <PageHeader
        title="My Products"
        subtitle="Add, update and remove the products you sell. Keep unit prices current so buyers always see the right price."
        actions={
          <Button to="/products/new" icon={Plus}>
            Add Product
          </Button>
        }
      />

      <div className="mb-6 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-blue-200 bg-blue-50 px-5 py-4 text-blue-800">
        <div className="flex items-center gap-4">
          <Eye size={20} className="shrink-0" aria-hidden="true" />
          <div>
            <p className="text-[15px] font-semibold">Your products are public</p>
            <p className="text-sm">
              All BuildWise users can see your listed products with their unit price and stock.
              {lastUpdate && ` Last price update: ${lastUpdateText(lastUpdate)}.`}
            </p>
          </div>
        </div>
        <Button variant="secondary" to="/marketplace" icon={Eye}>
          View as buyer
        </Button>
      </div>

      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4 2xl:gap-6">
        <StatCard
          icon={Package}
          label="Total Products"
          value={products.length}
          note={`Across ${categoryCount} ${categoryCount === 1 ? 'category' : 'categories'}`}
        />
        <StatCard icon={CircleCheck} label="In Stock" value={countOf('In stock')} note="Ready to sell" />
        <StatCard icon={TriangleAlert} label="Low / Out of Stock" value={low + out} note={`${low} low stock · ${out} out of stock`} />
        <StatCard
          icon={Tag}
          label="Prices Updated This Week"
          value={updatedThisWeek}
          note={lastUpdate ? `Last update ${lastUpdateText(lastUpdate)}` : 'No prices yet'}
        />
      </div>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-4 p-4 sm:px-6">
          <FilterTabs
            tabs={[
              { label: 'All', count: products.length },
              ...STOCK_LEVELS.map((label) => ({ label, count: countOf(label) })),
            ]}
            active={filters.tab}
            onChange={setFilter('tab')}
          />
          <div className="grid w-full gap-3 sm:w-auto sm:grid-cols-[minmax(0,18rem)_auto_auto]">
            <SearchInput
              label="Search products"
              placeholder="Search by product or brand"
              value={filters.search}
              onChange={setFilter('search')}
            />
            <FilterSelect
              label="Category"
              value={filters.category}
              options={[ALL_CATEGORIES, ...categoriesFor(account.accountType)]}
              onChange={setFilter('category')}
            />
            <FilterSelect label="Sort by" value={filters.sort} options={Object.keys(SORTS)} onChange={setFilter('sort')} />
          </div>
        </div>
        <div className="relative overflow-x-auto">
          <table className="w-full min-w-[1100px] text-sm">
            <TableHead columns={['Product', 'Category', 'Brand', 'Unit', 'Unit price', 'Stock', 'Actions']} />
            <tbody>
              {visible.map((product) => (
                <ProductRow key={product.id} product={product} onRemove={setRemoving} />
              ))}
              {!visible.length && (
                <tr className="border-b border-line">
                  <td colSpan={7} className="px-6 py-10 text-center text-muted">
                    {products.length ? 'No products match these filters.' : 'You have not added any products yet.'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <Pagination page={currentPage} total={filtered.length} noun="products" onChange={setPage} />
      </Card>

      <RemoveProductDialog
        product={removing}
        onClose={() => setRemoving(null)}
        onConfirm={async ({ id }) => {
          await removeProduct(id)
          setRemoving(null)
        }}
      />
    </>
  )
}
