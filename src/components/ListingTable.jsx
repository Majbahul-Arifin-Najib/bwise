import { useState } from 'react'
import { FilterSelect, SearchInput } from './fields.jsx'
import ProductTable from './ProductTable.jsx'
import { Card } from './ui.jsx'

const ALL = 'All categories'

/** One seller's products, with a search box and a category filter. */
export default function ListingTable({ products }) {
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState(ALL)

  const query = search.trim().toLowerCase()
  const filtered = products.filter(
    (p) => (category === ALL || p.category === category) && `${p.name} ${p.brand}`.toLowerCase().includes(query),
  )

  return (
    <Card>
      <div className="grid gap-3 p-4 sm:grid-cols-[minmax(0,22rem)_auto] sm:justify-between sm:px-6">
        <SearchInput label="Search products" placeholder="Search by product or brand" value={search} onChange={setSearch} />
        <FilterSelect
          label="Category"
          value={category}
          options={[ALL, ...new Set(products.map((p) => p.category).sort())]}
          onChange={setCategory}
        />
      </div>
      <ProductTable
        key={`${query}|${category}`}
        products={filtered}
        emptyText={products.length ? 'No products match your search.' : 'No products are listed yet.'}
      />
    </Card>
  )
}
