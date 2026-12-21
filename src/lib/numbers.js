const LIMIT = 1e12

/** Parses '85,00,000' or '97.50'. Returns NaN for anything that is not a plain number. */
export function parseNumber(text) {
  const plain = String(text).replace(/,/g, '').trim()
  return /^\d+(\.\d{1,2})?$/.test(plain) && Number(plain) < LIMIT ? Number(plain) : NaN
}

/** South Asian digit grouping, as in the design: 8500000 becomes '85,00,000'. */
export const formatNumber = (value) => value.toLocaleString('en-IN', { maximumFractionDigits: 2 })

export const formatBDT = (value) => `BDT ${formatNumber(value)}`

/** Tidies what was typed, leaving invalid input alone so its error makes sense. */
export function tidyNumber(text) {
  const value = parseNumber(text)
  return Number.isNaN(value) ? text : formatNumber(value)
}
