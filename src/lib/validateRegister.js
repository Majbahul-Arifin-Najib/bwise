import { ACCOUNT_TYPES } from '../data/options.js'
import { validateLogin } from './validateLogin.js'

export const isSellerType = (accountType) => ACCOUNT_TYPES[accountType]?.role === 'seller'

export function validateRegister(values) {
  const errors = validateLogin(values)
  const isSeller = isSellerType(values.accountType)
  const require = (name, label) => {
    if (!values[name].trim()) errors[name] = `${label} is required.`
  }

  if (!values.accountType) errors.accountType = 'Select an account type.'
  require('name', isSeller ? 'Shop name' : 'Name')
  if (isSeller) {
    require('area', 'Area')
    require('shopAddress', 'Shop address')
  }
  if (!errors.password && values.confirm !== values.password)
    errors.confirm = 'Passwords do not match.'
  return errors
}
