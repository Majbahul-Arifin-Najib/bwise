import { useEffect, useState } from 'react'
import { RotateCcw } from 'lucide-react'
import { useSearchParams } from 'react-router'
import { FilterSelect, SearchInput } from '../components/fields.jsx'
import LoadState from '../components/LoadState.jsx'
import ProductTable from '../components/ProductTable.jsx'
import { Card, PageHeader } from '../components/ui.jsx'
import { ACCOUNT_TYPES } from '../data/options.js'
import { parseNumber } from '../lib/numbers.js'
import { useLoad } from '../lib/useLoad.js'

const TYPING_DELAY_MS = 350
const SORTS = { 'Name (A–Z)': 'name', 'Price: low to high': 'price_asc', 'Price: high to low': 'price_desc' }
const ALL = { sellerType: 'All sellers', category: 'All categories', brand: 'All brands', area: 'All areas' }

/** Lets a filter's label list stand in for its values: '' means "all". */
function choice(labels, value) {
  const label = Object.entries(labels).find(([, v]) => v === value)?.[0]
  return { value: label ?? Object.keys(labels)[0], options: Object.keys(labels) }
}

function PriceInput({ label, value, onChange, error }) {
  return (
    <div>
      <label className="sr-only" htmlFor={label}>
        {label}
      </label>
      <div className="relative">
        <span className="pointer-events-none absolute inset-y-0 left-3 flex items-center text-xs text-muted">BDT</span>
        <input
          id={label}
          inputMode="decimal"
          placeholder={label}
          value={value}
          aria-invalid={Boolean(error)}
          onChange={(event) => onChange(event.target.value)}
          className={`h-10 w-full rounded-lg border bg-white pr-3 pl-11 text-sm outline-none placeholder:text-gray-400 focus:ring-2 ${
            error ? 'border-danger focus:ring-danger/30' : 'border-line focus:border-action focus:ring-action/30'
          }`}
        />
      </div>
    </div>
  )
}

/** Text boxes update the list a moment after typing stops, not on every key. */
function useTyped(value, commit) {
  const [text, setText] = useState(value)
  useEffect(() => setText(value), [value])
  useEffect(() => {
    if (text === value) return
    const timer = setTimeout(() => commit(text), TYPING_DELAY_MS)
    return () => clearTimeout(timer)
  }, [text, value, commit])
  return [text, setText]
}

const priceError = (text) => (text.trim() && Number.isNaN(parseNumber(text)) ? 'Enter a price, for example 500.' : '')

export default function MarketplacePage() {
  const [params, setParams] = useSearchParams()
  const get = (name) => params.get(name) ?? ''
  const options = useLoad('/marketplace/options')

  const set = (changes) =>
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        for (const [name, value] of Object.entries(changes)) {
          if (value) next.set(name, value)
          else next.delete(name)
        }
        return next
      },
      { replace: true },
    )

  const [search, setSearch] = useTyped(get('q'), (q) => set({ q: q.trim() }))
  const [minText, setMinText] = useTyped(get('minPrice'), (v) => !priceError(v) && set({ minPrice: v.trim() }))
  const [maxText, setMaxText] = useTyped(get('maxPrice'), (v) => !priceError(v) && set({ maxPrice: v.trim() }))
  const minError = priceError(minText)
  const rangeError =
    priceError(maxText) ||
    (!minError && minText.trim() && maxText.trim() && parseNumber(minText) > parseNumber(maxText)
      ? 'The maximum price is below the minimum.'
      : '')

  // Prices go to the server without commas; a reversed range is not sent at all.
  const query = new URLSearchParams(params)
  for (const name of ['minPrice', 'maxPrice']) {
    if (query.get(name)) query.set(name, String(parseNumber(query.get(name))))
  }
  if (rangeError) query.delete('maxPrice')
  const { data, error, retry } = useLoad(`/marketplace?${query}`)

  const sellerType = get('sellerType')
  const categories = options.data
    ? Object.entries(options.data.categories)
        .filter(([type]) => !sellerType || type === sellerType)
        .flatMap(([, names]) => names)
    : []
  const sellerTypes = { [ALL.sellerType]: '', [ACCOUNT_TYPES.raw_material.label + 's']: 'raw_material', [ACCOUNT_TYPES.sanitaryware.label + 's']: 'sanitaryware' }
  const list = (all, values) => Object.fromEntries([[all, ''], ...values.map((v) => [v, v])])
  const selects = [
    ['sellerType', 'Seller type', sellerTypes],
    ['category', 'Category', list(ALL.category, categories)],
    ['brand', 'Brand', list(ALL.brand, options.data?.brands ?? [])],
    ['area', 'Area', list(ALL.area, options.data?.areas ?? [])],
  ]
  const sort = choice(SORTS, get('sort') || 'name')
  const filtered = [...params.keys()].some((name) => name !== 'sort')

  return (
    <>
      <PageHeader
        title="Marketplace"
        subtitle="Search products from every BuildWise seller, filter them, and compare prices across sellers."
      />
      <Card>
        <div className="grid gap-3 border-b border-line p-4 sm:px-6">
          <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_14rem]">
            <SearchInput
              label="Search products"
              placeholder="Search by product, brand, category or seller"
              value={search}
              onChange={setSearch}
            />
            <FilterSelect
              label="Sort by"
              value={sort.value}
              options={sort.options}
              onChange={(label) => set({ sort: SORTS[label] === 'name' ? '' : SORTS[label] })}
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-[repeat(4,minmax(0,1fr))_9rem_9rem_auto]">
            {selects.map(([name, label, labels]) => {
              const current = choice(labels, get(name))
              return (
                <FilterSelect
                  key={name}
                  label={label}
                  value={current.value}
                  options={current.options}
                  onChange={(picked) =>
                    // A category from the other seller type would show nothing, so it is cleared.
                    set({ [name]: labels[picked], ...(name === 'sellerType' && { category: '' }) })
                  }
                />
              )
            })}
            <PriceInput label="Min price" value={minText} onChange={setMinText} error={minError} />
            <PriceInput label="Max price" value={maxText} onChange={setMaxText} error={rangeError} />
            <button
              type="button"
              disabled={!filtered}
              onClick={() => setParams(params.get('sort') ? { sort: params.get('sort') } : {}, { replace: true })}
              className="inline-flex h-10 items-center justify-center gap-2 rounded-lg px-3 text-sm font-medium text-action hover:bg-action-soft disabled:cursor-not-allowed disabled:text-gray-400 disabled:hover:bg-transparent"
            >
              <RotateCcw size={16} aria-hidden="true" /> Clear filters
            </button>
          </div>
          {(minError || rangeError || options.error) && (
            <p role="alert" className="text-[13px] text-danger-text">
              {minError || rangeError || options.error}
            </p>
          )}
        </div>
        {data ? (
          <>
            <p role="status" className="px-6 pt-4 text-sm text-muted">
              {data.length === 1 ? '1 product' : `${data.length} products`}
              {filtered ? ' match your filters' : ' listed'}
            </p>
            <ProductTable
              key={query.toString()}
              products={data}
              showSeller
              emptyText={filtered ? 'No products match your filters. Try clearing some of them.' : 'No products are listed yet.'}
            />
          </>
        ) : (
          <div className="p-4">
            <LoadState error={error} retry={retry} />
          </div>
        )}
      </Card>
    </>
  )
}
