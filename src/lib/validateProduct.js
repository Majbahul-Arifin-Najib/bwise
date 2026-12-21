import { parseNumber } from './numbers.js'

const MAX_NAME = 100
const isBlank = (value) => !value.trim()

export function validateProduct(values) {
  const errors = {}

  if (isBlank(values.name)) errors.name = 'Product name is required.'
  else if (values.name.trim().length > MAX_NAME)
    errors.name = `Product name must be ${MAX_NAME} characters or fewer.`
  if (!values.category) errors.category = 'Select a category.'
  if (isBlank(values.brand)) errors.brand = 'Brand is required. Write "Generic" if there is none.'
  if (!values.unit) errors.unit = 'Select a unit.'

  if (isBlank(values.price)) errors.price = 'Unit price is required.'
  else if (!(parseNumber(values.price) > 0)) errors.price = 'Enter a price greater than 0.'

  if (!values.stock) errors.stock = 'Select stock availability.'
  if (!isBlank(values.quantity) && !Number.isInteger(parseNumber(values.quantity)))
    errors.quantity = 'Enter a whole number, or leave it empty.'
  return errors
}
