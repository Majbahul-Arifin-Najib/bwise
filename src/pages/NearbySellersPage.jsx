// Member-3 (2.3): sellers near a project site, a shop or an area, on a map and in a list.
import { useEffect, useState } from 'react'
import { Award, ExternalLink, MapPin, Navigation, Package, Store } from 'lucide-react'
import { Link } from 'react-router'
import LoadState from '../components/LoadState.jsx'
import SellersMap, { MAP_COLOURS } from '../components/SellersMap.jsx'
import { BestSellerBadge, RatingText } from '../components/Stars.jsx'
import { FilterSelect } from '../components/fields.jsx'
import { Button, Card, PageHeader } from '../components/ui.jsx'
import { ACCOUNT_TYPES } from '../data/options.js'
import { plural } from '../lib/dates.js'
import { useLoad } from '../lib/useLoad.js'
import { useStore } from '../store.jsx'

const RADII = { '1 km': 1, '2 km': 2, '5 km': 5, '10 km': 10, '20 km': 20, '50 km': 50 }
const TYPES = { 'All sellers': 'all', 'Raw material sellers': 'raw_material', 'Sanitaryware sellers': 'sanitaryware' }
const labelOf = (map, value) => Object.keys(map).find((key) => map[key] === value)

function placesFrom(origins) {
  const places = []
  if (origins.shop?.lat != null) places.push({ key: 'shop', label: `My shop (${origins.shop.area})`, ...origins.shop })
  for (const project of origins.projects)
    places.push({ key: `project:${project.id}`, label: `${project.name} (${project.area})`, ...project })
  for (const area of origins.areas) places.push({ key: `area:${area.name}`, label: area.name, approximate: true, ...area })
  return places
}

function ShopLocation({ shop, pin, setPin, picking, setPicking, onSaved }) {
  const { request } = useStore()
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const save = async () => {
    setSaving(true)
    setError('')
    try {
      await request('PUT', '/seller/location', { latitude: pin.lat, longitude: pin.lng })
      setPicking(false)
      setPin(null)
      onSaved()
    } catch (problem) {
      setError(problem.message)
    } finally {
      setSaving(false)
    }
  }
  return (
    <Card className="mb-6 flex flex-wrap items-center justify-between gap-4 p-5">
      <div className="min-w-0">
        <p className="text-[15px] font-semibold">Your shop's location</p>
        <p className="text-sm text-muted">
          {picking
            ? pin
              ? `New location: ${pin.lat.toFixed(5)}, ${pin.lng.toFixed(5)}. Save it, or click the map again.`
              : 'Click your shop on the map.'
            : shop.approximate
              ? `Placed at the centre of ${shop.area}, so distances to your shop are approximate. Pin it for exact distances.`
              : `Pinned at ${shop.lat.toFixed(5)}, ${shop.lng.toFixed(5)}.`}
        </p>
        {error && (
          <p role="alert" className="mt-1 text-sm text-danger-text">
            {error}
          </p>
        )}
      </div>
      <div className="flex gap-2">
        {picking ? (
          <>
            <Button variant="secondary" onClick={() => {
                setPicking(false)
                setPin(null)
              }}>
              Cancel
            </Button>
            <Button disabled={!pin || saving} onClick={save}>
              {saving ? 'Saving…' : 'Save location'}
            </Button>
          </>
        ) : (
          <Button variant="secondary" icon={MapPin} onClick={() => setPicking(true)}>
            Pin my shop
          </Button>
        )}
      </div>
    </Card>
  )
}

export default function NearbySellersPage() {
  const { account } = useStore()
  const origins = useLoad('/nearby/origins')
  const [placeKey, setPlaceKey] = useState('')
  const [radius, setRadius] = useState(5)
  const [type, setType] = useState('all')
  const [selectedId, setSelectedId] = useState(null)
  const [picking, setPicking] = useState(false)
  const [pin, setPin] = useState(null)

  const places = origins.data ? placesFrom(origins.data) : []
  const chosen = places.find((p) => p.key === placeKey) ?? places[0]
  useEffect(() => setSelectedId(null), [placeKey, radius, type])

  const path = chosen && `/nearby?lat=${chosen.lat}&lng=${chosen.lng}&radius=${radius}&type=${type}`
  const result = useLoad(path ?? '/nearby/origins')
  const found = path && result.data?.sellers ? result.data : null

  if (!origins.data) return <LoadState error={origins.error} retry={origins.retry} />

  return (
    <>
      <PageHeader
        title="Nearby sellers"
        subtitle="Find raw material and sanitaryware shops close to your site, with their ratings and distance."
        actions={
          <Button variant="secondary" icon={Award} to="/best-sellers">
            Best sellers
          </Button>
        }
      />
      {account.role === 'seller' && origins.data.shop && (
        <ShopLocation
          shop={origins.data.shop}
          pin={pin}
          setPin={setPin}
          picking={picking}
          setPicking={setPicking}
          onSaved={origins.retry}
        />
      )}
      <Card className="mb-6 grid gap-3 p-4 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1fr)] sm:px-6">
        <label className="grid gap-1 text-sm">
          <span className="font-medium">Search from</span>
          <FilterSelect
            label="Search from"
            value={chosen.label}
            options={places.map((p) => p.label)}
            onChange={(label) => setPlaceKey(places.find((p) => p.label === label).key)}
          />
        </label>
        <label className="grid gap-1 text-sm">
          <span className="font-medium">Within</span>
          <FilterSelect label="Within" value={labelOf(RADII, radius)} options={Object.keys(RADII)} onChange={(l) => setRadius(RADII[l])} />
        </label>
        <label className="grid gap-1 text-sm">
          <span className="font-medium">Seller type</span>
          <FilterSelect label="Seller type" value={labelOf(TYPES, type)} options={Object.keys(TYPES)} onChange={(l) => setType(TYPES[l])} />
        </label>
        {chosen.approximate && (
          <p className="text-[13px] text-muted sm:col-span-3">
            {chosen.key.startsWith('area:') ? 'Searching from the centre of the area.' : 'This place has no exact coordinates, so the centre of its area is used.'}
          </p>
        )}
      </Card>

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="grid gap-3">
          <SellersMap
            origin={{ lat: chosen.lat, lng: chosen.lng, label: chosen.label }}
            radius={radius}
            sellers={found?.sellers ?? []}
            selectedId={selectedId}
            onSelect={setSelectedId}
            onPick={picking ? (lat, lng) => setPin({ lat, lng }) : undefined}
            pin={pin}
          />
          <p className="flex flex-wrap gap-x-5 gap-y-1 text-[13px] text-muted">
            {[
              ['Search point', MAP_COLOURS.origin],
              ['Raw material', MAP_COLOURS.raw_material],
              ['Sanitaryware', MAP_COLOURS.sanitaryware],
            ].map(([label, colour]) => (
              <span key={label} className="inline-flex items-center gap-1.5">
                <span className="size-3 rounded-full" style={{ background: colour }} aria-hidden="true" /> {label}
              </span>
            ))}
            <span className="inline-flex items-center gap-1.5">
              <span className="size-3 rounded-full border-[3px]" style={{ borderColor: MAP_COLOURS.best }} aria-hidden="true" /> Best seller
            </span>
          </p>
        </div>

        <Card>
          <div className="border-b border-line px-5 py-4">
            {found ? (
              <p role="status" className="text-sm">
                <span className="font-semibold">{plural(found.sellers.length, 'seller')}</span> within {radius} km
                {found.withoutLocation > 0 && (
                  <span className="text-muted"> · {plural(found.withoutLocation, 'shop')} without a known location not shown</span>
                )}
              </p>
            ) : (
              <p role="status" className="text-sm text-muted">{result.error || 'Searching…'}</p>
            )}
          </div>
          {found && !found.sellers.length && (
            <p className="px-5 py-10 text-center text-sm text-muted">No sellers this close. Try a larger distance.</p>
          )}
          <ul className="max-h-[560px] divide-y divide-line overflow-y-auto">
            {found?.sellers.map((seller) => (
              <li key={seller.id} className={seller.id === selectedId ? 'bg-action-soft' : ''}>
                <div className="grid gap-1.5 px-5 py-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setSelectedId(seller.id)}
                      className="text-left text-[15px] font-semibold hover:underline focus-visible:outline-2 focus-visible:outline-action"
                    >
                      {seller.name}
                    </button>
                    {seller.isBestSeller && <BestSellerBadge />}
                    {seller.isYou && <span className="text-[13px] text-muted">(you)</span>}
                  </div>
                  <p className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
                    <span className="inline-flex items-center gap-1">
                      <Store size={14} aria-hidden="true" /> {ACCOUNT_TYPES[seller.type].label}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <MapPin size={14} aria-hidden="true" /> {seller.area}
                    </span>
                    <span className="inline-flex items-center gap-1 font-medium text-ink">
                      <Navigation size={14} aria-hidden="true" /> {seller.distanceKm.toFixed(1)} km
                      {seller.approximate && <span className="font-normal text-muted">(approx.)</span>}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Package size={14} aria-hidden="true" /> {plural(seller.productCount, 'product')}
                    </span>
                  </p>
                  <RatingText average={seller.rating} count={seller.reviewCount} size={14} />
                  <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm font-medium">
                    {!seller.isYou && (
                      <Link to={`/sellers/${seller.id}`} className="text-action hover:underline">
                        View shop & reviews
                      </Link>
                    )}
                    <a
                      href={`https://www.google.com/maps/dir/?api=1&origin=${chosen.lat},${chosen.lng}&destination=${seller.lat},${seller.lng}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-action hover:underline"
                    >
                      Directions <ExternalLink size={13} aria-hidden="true" />
                      <span className="sr-only">(opens Google Maps in a new tab)</span>
                    </a>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  )
}
