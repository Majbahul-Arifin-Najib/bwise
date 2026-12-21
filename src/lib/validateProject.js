import { parseDMY } from './dates.js'
import { parseNumber } from './numbers.js'

const MAX_NAME = 100
const isBlank = (value) => !value.trim()

const dateError = (value, label) => {
  if (isBlank(value)) return `${label} is required.`
  if (!parseDMY(value)) return 'Enter a real date as DD/MM/YYYY.'
  return ''
}

export function validateProject(values) {
  const errors = {}
  const set = (name, message) => {
    if (message) errors[name] = message
  }

  if (isBlank(values.name)) set('name', 'Project name is required.')
  else if (values.name.trim().length > MAX_NAME)
    set('name', `Project name must be ${MAX_NAME} characters or fewer.`)
  if (!values.type) set('type', 'Select a project type.')
  if (!values.division) set('division', 'Select a division.')
  if (!values.district) set('district', 'Select a district.')
  if (isBlank(values.area)) set('area', 'Area / Thana is required.')

  if (isBlank(values.budget)) set('budget', 'Planned budget is required.')
  else if (!(parseNumber(values.budget) > 0)) set('budget', 'Enter an amount greater than 0.')
  if (!values.status) set('status', 'Select a project status.')

  set('startDate', dateError(values.startDate, 'Expected start date'))
  set('endDate', dateError(values.endDate, 'Expected end date'))
  if (
    !errors.startDate &&
    !errors.endDate &&
    parseDMY(values.endDate) <= parseDMY(values.startDate)
  ) {
    set('endDate', 'End date must be after the start date.')
  }
  return errors
}
