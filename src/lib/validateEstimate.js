// The same rules the server applies when an estimation is saved (backend/app/validation.py).
import options from '../../shared/options.json'

export const ESTIMATE_UNITS = options.estimateUnits
export const ITEM_CATEGORIES = options.itemCategories
const MAX_NAME = 200
const MAX_TITLE = 100

/** '1,200.5' to 1200.5, or NaN unless it is a number above 0 with at most 3 decimals. */
export function parseQuantity(text) {
  const plain = String(text).replace(/,/g, '').trim()
  return /^\d+(\.\d{1,3})?$/.test(plain) && Number(plain) > 0 && Number(plain) < 1e11 ? Number(plain) : NaN
}

/** A message per field that still needs fixing. */
export function rowProblems(row) {
  const problems = {}
  if (!row.name.trim()) problems.name = 'Item name is missing.'
  else if (row.name.trim().length > MAX_NAME) problems.name = `Item name must be ${MAX_NAME} characters or fewer.`
  if (!ITEM_CATEGORIES[row.category]) problems.category = 'Choose a category.'
  if (!String(row.quantity).trim()) problems.quantity = 'Quantity is missing.'
  else if (Number.isNaN(parseQuantity(row.quantity)))
    problems.quantity = 'Quantity must be a number greater than 0, with at most 3 decimal places.'
  if (!ESTIMATE_UNITS.includes(row.unit)) problems.unit = 'Choose a supported unit.'
  return problems
}

export function titleProblem(title) {
  if (!title.trim()) return 'Give the estimation a title.'
  if (title.trim().length > MAX_TITLE) return `Title must be ${MAX_TITLE} characters or fewer.`
  return ''
}
