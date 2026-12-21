// Converts between form values, which are all text, and what the API sends and receives.
import { UNITS } from '../data/options.js'
import { parseDMY, toDMY } from './dates.js'
import { formatNumber, parseNumber } from './numbers.js'

export const EMPTY_PROJECT = {
  name: '',
  type: '',
  division: '',
  district: '',
  area: '',
  address: '',
  budget: '',
  status: 'Planning',
  startDate: '',
  endDate: '',
}

export const projectToForm = (project) => ({
  name: project.name,
  type: project.type,
  division: project.division,
  district: project.district,
  area: project.area,
  address: project.address,
  budget: formatNumber(project.budget),
  status: project.status,
  startDate: toDMY(project.startDate),
  endDate: toDMY(project.endDate),
})

export const projectFromForm = (form) => ({
  ...form,
  budget: parseNumber(form.budget),
  startDate: parseDMY(form.startDate),
  endDate: parseDMY(form.endDate),
})

/** 'Road 7, Dhanmondi' when the address names a road, otherwise just the area. */
export function siteLabel({ address, area }) {
  const road = address.split(',').map((part) => part.trim()).find((part) => /^road\b/i.test(part))
  return road ? `${road}, ${area}` : area
}

export const EMPTY_PRODUCT = {
  name: '',
  category: '',
  brand: '',
  unit: '',
  price: '',
  stock: 'In stock',
  quantity: '',
}

export const productToForm = (product) => ({
  name: product.name,
  category: product.category,
  brand: product.brand,
  unit: product.unit,
  price: formatNumber(product.price),
  stock: product.stock,
  quantity: product.quantity === null ? '' : formatNumber(product.quantity),
})

export const productFromForm = (form) => ({
  ...form,
  price: parseNumber(form.price),
  quantity: form.quantity.trim() ? parseNumber(form.quantity) : null,
})

export function stockText({ stock, quantity, unit }) {
  if (stock === 'Out of stock') return 'Not available right now'
  if (quantity === null || Number.isNaN(quantity)) return 'Quantity not set'
  const word = quantity === 1 ? unit.toLowerCase() : UNITS[unit]
  return `${formatNumber(quantity)} ${word ?? ''} available`.replace('  ', ' ')
}
