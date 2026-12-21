// Member-3 (2.3): an OpenStreetMap map of the search point, the search circle and nearby shops.
import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

const COLOURS = { raw_material: '#1d4ed8', sanitaryware: '#0f766e', origin: '#cc4a12', best: '#f59e0b' }

/**
 * `origin` is { lat, lng, label }; `sellers` are rows from /api/nearby. Clicking a shop calls
 * `onSelect(id)`. When `onPick` is given, clicking the map reports that point instead.
 */
export default function SellersMap({ origin, radius, sellers, selectedId, onSelect, onPick, pin }) {
  const box = useRef(null)
  const map = useRef(null)
  const layer = useRef(null)
  const handlers = useRef({ onSelect, onPick })
  handlers.current = { onSelect, onPick }

  useEffect(() => {
    // Start over Dhaka; the search circle then sets the real view.
    const created = L.map(box.current, { scrollWheelZoom: false }).setView([23.78, 90.4], 12)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(created)
    created.on('click', (event) => handlers.current.onPick?.(event.latlng.lat, event.latlng.lng))
    layer.current = L.layerGroup().addTo(created)
    map.current = created
    return () => {
      created.remove()
      map.current = null
    }
  }, [])

  // Zoom to the search circle when the place or distance changes.
  useEffect(() => {
    if (!map.current || !origin) return
    // toBounds takes the box's full width in metres, so the circle's diameter.
    map.current.fitBounds(L.latLng(origin.lat, origin.lng).toBounds(radius * 2000), { padding: [16, 16] })
  }, [origin?.lat, origin?.lng, radius]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!layer.current || !origin) return
    layer.current.clearLayers()
    L.circle([origin.lat, origin.lng], {
      radius: radius * 1000,
      color: COLOURS.origin,
      weight: 1.5,
      fillOpacity: 0.06,
      interactive: false,
    }).addTo(layer.current)
    L.circleMarker([origin.lat, origin.lng], { radius: 9, color: '#fff', weight: 3, fillColor: COLOURS.origin, fillOpacity: 1 })
      .bindTooltip(origin.label || 'Search point')
      .addTo(layer.current)
    for (const seller of sellers) {
      const selected = seller.id === selectedId
      L.circleMarker([seller.lat, seller.lng], {
        radius: selected ? 11 : 8,
        color: seller.isBestSeller ? COLOURS.best : '#fff',
        weight: seller.isBestSeller || selected ? 4 : 2,
        fillColor: COLOURS[seller.type],
        fillOpacity: 0.9,
      })
        .bindTooltip(`${seller.name} · ${seller.distanceKm.toFixed(1)} km`)
        .on('click', () => handlers.current.onSelect?.(seller.id))
        .addTo(layer.current)
    }
    if (pin) {
      L.circleMarker([pin.lat, pin.lng], { radius: 10, color: '#111827', weight: 3, fillColor: '#fff', fillOpacity: 1 })
        .bindTooltip('Your shop (new location)', { permanent: true, direction: 'top' })
        .addTo(layer.current)
    }
  }, [origin, radius, sellers, selectedId, pin])

  return (
    <div
      ref={box}
      role="region"
      aria-label="Map of nearby sellers"
      className={`h-[420px] w-full rounded-xl border border-line ${onPick ? 'cursor-crosshair' : ''}`}
    />
  )
}

export const MAP_COLOURS = COLOURS
