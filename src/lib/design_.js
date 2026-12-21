// Shared by the design page, the 3D viewer and the CAD plan (feature 3.7).

export const USE_LABELS = {
  living: 'Living room',
  dining: 'Dining',
  kitchen: 'Kitchen',
  bath: 'Bath',
  bedroom: 'Bedroom',
  master_bedroom: 'Master bedroom',
  lounge: 'Lounge',
  study: 'Study',
  prayer: 'Prayer room',
  guest: 'Guest room',
  passage: 'Passage',
  lobby: 'Lobby',
  stair: 'Stair',
  balcony: 'Balcony',
  parking: 'Parking',
  generator: 'Generator',
  pump: 'Pump room',
  store: 'Store',
  servant: "Servant's room",
  parents_bedroom: "Parents' bedroom",
  electric: 'Electric room',
}

/** Floor colours in the 3D view, by room type. */
export const FLOOR_TINTS = {
  living: '#f5e6c8',
  lounge: '#f5e6c8',
  dining: '#f3dcc0',
  kitchen: '#dbe7d3',
  bath: '#cfe3ef',
  bedroom: '#e8d9ef',
  master_bedroom: '#e3cfee',
  parents_bedroom: '#e8d9ef',
  guest: '#e8d9ef',
  servant: '#ece5dc',
  study: '#e6e2d3',
  prayer: '#f0ead6',
  passage: '#e7e5e4',
  lobby: '#e7e5e4',
  stair: '#d6d3d1',
  balcony: '#d9ead3',
  parking: '#cbd5e1',
  generator: '#d4d4d8',
  pump: '#d4d4d8',
  electric: '#d4d4d8',
  store: '#e5e0d8',
}

/** 13.9583 becomes 13'-11½", to the nearest half inch. */
export function feetInches(feet) {
  const inches = Math.round(Math.abs(feet) * 24) / 2
  const whole = Math.floor(inches / 12)
  const rest = inches - whole * 12
  return `${whole}'-${Math.floor(rest)}${rest % 1 ? '½' : ''}"`
}

/** Which way north points on a plan whose bottom edge faces the road, in degrees clockwise. */
export const NORTH_ROTATION = { south: 0, east: 90, north: 180, west: 270 }

export const marketplaceSearch = (term) => `/marketplace?q=${encodeURIComponent(term)}`
