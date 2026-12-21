export const MIN_PASSWORD_LENGTH = 8

const EMAIL_PATTERN = /^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/

const validators = {
  email(value) {
    const email = value.trim()
    if (!email) return 'Email is required.'
    if (!EMAIL_PATTERN.test(email)) return 'Enter a valid email address.'
    return ''
  },
  password(value) {
    if (!value) return 'Password is required.'
    if (value.length < MIN_PASSWORD_LENGTH) {
      return `Password must be at least ${MIN_PASSWORD_LENGTH} characters.`
    }
    return ''
  },
}

/** Returns only the fields that failed, e.g. { email: 'Email is required.' }. */
export function validateLogin(values) {
  const errors = {}
  for (const [name, validate] of Object.entries(validators)) {
    const message = validate(values[name] ?? '')
    if (message) errors[name] = message
  }
  return errors
}
