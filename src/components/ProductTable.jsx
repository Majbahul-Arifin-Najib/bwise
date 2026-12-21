import { useState } from 'react'
import { MessageSquare, Scale } from 'lucide-react'
import { Link } from 'react-router'
import { CATEGORY_STYLES } from '../data/options.js'
import { plural } from '../lib/dates.js'
import { formatBDT } from '../lib/numbers.js'
import { stockText } from '../lib/records.js'
import { useStore } from '../store.jsx'
import CompareDialog from './CompareDialog.jsx'
import MessageDialog from './MessageDialog.jsx'
import { Badge, Button, IconBox, PAGE_SIZE, Pagination, TableHead } from './ui.jsx'

/**
 * Marketplace products as buyers see them. Each row can compare its price with other sellers;
 * project managers can also message the seller. Give it a new `key` to go back to page 1.
 */
export default function ProductTable({ products, showSeller, emptyText }) {
  const { account } = useStore()
  const [page, setPage] = useState(1)
  const [asking, setAsking] = useState(null)
  const [comparing, setComparing] = useState(null)
  const isManager = account.role === 'project_manager'

  const visible = products.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)
  const columns = ['Product', 'Brand', showSeller && 'Seller', 'Unit price', 'Stock', 'Actions'].filter(Boolean)
  const cell = 'px-6 py-4'

  return (
    <>
      <div className="relative overflow-x-auto">
        <table className="w-full min-w-[980px] text-sm">
          <TableHead columns={columns} />
          <tbody>
            {visible.map((product) => {
              const { Icon, tone } = CATEGORY_STYLES[product.category]
              const others = product.compareCount ?? 0
              return (
                <tr key={product.id} className="border-b border-line">
                  <td className={cell}>
                    <div className="flex items-center gap-4">
                      <IconBox icon={Icon} tone={tone} />
                      <div>
                        <p className="text-[15px] font-semibold">{product.name}</p>
                        <p className="text-[13px] text-muted">{product.category}</p>
                      </div>
                    </div>
                  </td>
                  <td className={cell}>{product.brand}</td>
                  {showSeller && (
                    <td className={cell}>
                      <Link to={`/sellers/${product.seller.id}`} className="font-medium text-action hover:underline">
                        {product.seller.name}
                      </Link>
                      <p className="text-[13px] text-muted">{product.seller.area}</p>
                    </td>
                  )}
                  <td className={`${cell} whitespace-nowrap`}>
                    <span className="text-[15px] font-semibold">{formatBDT(product.price)}</span>{' '}
                    <span className="text-[13px] text-muted">/ {product.unit.toLowerCase()}</span>
                  </td>
                  <td className={`${cell} whitespace-nowrap`}>
                    <Badge status={product.stock} />
                    <p className="mt-1 text-[13px] text-muted">{stockText(product)}</p>
                  </td>
                  <td className={`${cell} text-right`}>
                    <div className="flex justify-end gap-2">
                      {others > 0 && (
                        <Button variant="secondary" icon={Scale} onClick={() => setComparing(product)}>
                          Compare
                          <span className="sr-only"> prices of {product.name}</span>
                          <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium text-muted">
                            {plural(others + 1, 'seller')}
                          </span>
                        </Button>
                      )}
                      {isManager && (
                        <Button variant="secondary" icon={MessageSquare} onClick={() => setAsking(product)}>
                          Message
                          <span className="sr-only"> {product.seller.name} about {product.name}</span>
                        </Button>
                      )}
                      {!others && !isManager && <span className="text-[13px] text-muted">Only this seller</span>}
                    </div>
                  </td>
                </tr>
              )
            })}
            {!visible.length && (
              <tr className="border-b border-line">
                <td colSpan={columns.length} className="px-6 py-10 text-center text-muted">
                  {emptyText}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <Pagination page={page} total={products.length} noun="products" onChange={setPage} />
      <MessageDialog
        target={asking && { productId: asking.id }}
        name={asking?.seller.name}
        about={`About ${asking?.name}.`}
        onClose={() => setAsking(null)}
      />
      <CompareDialog product={comparing} onClose={() => setComparing(null)} />
    </>
  )
}
