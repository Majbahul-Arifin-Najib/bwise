// Member-3 (1.3): the requirement form, checked with the same rules as the server
// (read_requirement in backend/app/validation.py).
import { parseDMY, toDMY, todayISO } from './dates.js'
import { parseQuantity, rowProblems } from './validateEstimate.js'

export const EMPTY_ITEM = { name: '', category: 'raw_material', quantity: '', unit: 'bag' }

export const requirementToForm = (requirement, project) => ({
  title: requirement?.title ?? '',
  area: requirement?.area ?? project?.area ?? '',
  neededBy: toDMY(requirement?.neededBy ?? ''),
  description: requirement?.description ?? '',
  items: requirement?.items.map(({ name, category, quantity, unit }) => ({ name, category, quantity: String(quantity), unit })) ?? [
    { ...EMPTY_ITEM },
  ],
})

export const requirementFromForm = (form) => ({
  title: form.title.trim(),
  area: form.area.trim(),
  neededBy: form.neededBy.trim() ? parseDMY(form.neededBy) : '',
  description: form.description.trim(),
  items: form.items.map((item) => ({ ...item, name: item.name.trim(), quantity: parseQuantity(item.quantity) })),
})

/** {field: message}, with item fields named like 'items.0.quantity'. */
export function requirementProblems(form) {
  const problems = {}
  if (!form.title.trim()) problems.title = 'Title is required.'
  else if (form.title.trim().length > 200) problems.title = 'Title must be 200 characters or fewer.'
  if (!form.area.trim()) problems.area = 'Delivery area is required.'
  if (form.neededBy.trim()) {
    const iso = parseDMY(form.neededBy)
    if (!iso) problems.neededBy = 'Enter a date as DD/MM/YYYY.'
    else if (iso < todayISO()) problems.neededBy = 'Choose today or a later date.'
  }
  if (form.description.trim().length > 500) problems.description = 'Notes must be 500 characters or fewer.'
  if (!form.items.length) problems.items = 'Add at least one item.'
  form.items.forEach((item, index) => {
    for (const [name, message] of Object.entries(rowProblems(item))) problems[`items.${index}.${name}`] = message
  })
  return problems
}
