import { useState } from 'react'
import { MapPin, MessageSquare, Store } from 'lucide-react'
import { useParams } from 'react-router'
import ListingTable from '../components/ListingTable.jsx'
import LoadState from '../components/LoadState.jsx'
import MessageDialog from '../components/MessageDialog.jsx'
import SellerReviews from '../components/SellerReviews.jsx'
import { Button, PageHeader } from '../components/ui.jsx'
import { ACCOUNT_TYPES } from '../data/options.js'
import { useLoad } from '../lib/useLoad.js'
import { useStore } from '../store.jsx'

export default function SellerPage() {
  const { id } = useParams()
  const { account } = useStore()
  const { data: seller, error, retry } = useLoad(`/sellers/${encodeURIComponent(id)}`)
  const [writing, setWriting] = useState(false)
  if (!seller) return <LoadState error={error} retry={retry} />

  return (
    <>
      <PageHeader
        crumbs={[{ label: 'Marketplace', to: '/marketplace' }, { label: seller.name }]}
        title={seller.name}
        subtitle={
          <div className="flex flex-wrap gap-x-5 gap-y-1 text-[15px]">
            <span className="inline-flex items-center gap-1.5">
              <Store size={16} aria-hidden="true" /> {ACCOUNT_TYPES[seller.type].label}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <MapPin size={16} aria-hidden="true" /> {seller.address}
            </span>
          </div>
        }
        actions={
          account.role === 'project_manager' && (
            <Button icon={MessageSquare} onClick={() => setWriting(true)}>
              Message Seller
            </Button>
          )
        }
      />
      <ListingTable products={seller.products} />
      <SellerReviews sellerId={seller.id} />
      <MessageDialog
        target={writing ? { sellerId: seller.id } : null}
        name={seller.name}
        about="Your message starts a conversation linked to one of your projects."
        onClose={() => setWriting(false)}
      />
    </>
  )
}
