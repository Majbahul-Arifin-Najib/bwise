// Dates are stored as 'YYYY-MM-DD' and timestamps as 'YYYY-MM-DDTHH:mm', both local time.
// Forms show and accept DD/MM/YYYY.
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const DAY_MS = 24 * 60 * 60 * 1000

const pad = (n) => String(n).padStart(2, '0')
const utc = (iso) => Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10))

export function nowISO() {
  const d = new Date()
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export const todayISO = () => nowISO().slice(0, 10)

/** 'DD/MM/YYYY' to 'YYYY-MM-DD', or '' if it is not a real date. */
export function parseDMY(text) {
  const match = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(text.trim())
  if (!match) return ''
  const [day, month, year] = match.slice(1).map(Number)
  const date = new Date(Date.UTC(year, month - 1, day))
  const isReal =
    year >= 1900 && date.getUTCMonth() === month - 1 && date.getUTCDate() === day
  return isReal ? `${year}-${pad(month)}-${pad(day)}` : ''
}

export const toDMY = (iso) =>
  iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : ''

export const formatDate = (iso) =>
  `${iso.slice(8, 10)} ${MONTHS[+iso.slice(5, 7) - 1]} ${iso.slice(0, 4)}`

export function formatTime(iso) {
  const hours = +iso.slice(11, 13)
  return `${hours % 12 || 12}:${iso.slice(14, 16)} ${hours < 12 ? 'AM' : 'PM'}`
}

export const formatDateTime = (iso) => `${formatDate(iso)}, ${formatTime(iso)}`

export const daysBetween = (fromISO, toISO) => Math.round((utc(toISO) - utc(fromISO)) / DAY_MS)

export const isToday = (iso) => iso.slice(0, 10) === todayISO()

/** '18 months', rounded to the nearest month, or '12 days' when under half a month. */
export function formatDuration(startISO, endISO) {
  let months =
    (+endISO.slice(0, 4) - +startISO.slice(0, 4)) * 12 + (+endISO.slice(5, 7) - +startISO.slice(5, 7))
  let days = +endISO.slice(8, 10) - +startISO.slice(8, 10)
  if (days < 0) {
    months -= 1
    days += 30
  }
  if (days >= 15) months += 1
  if (months === 0) return plural(daysBetween(startISO, endISO), 'day')
  return plural(months, 'month')
}

export const plural = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`
