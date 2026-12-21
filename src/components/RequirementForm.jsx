// Member-3 (1.3): writing or editing a material requirement.
import { useState } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import { DateInput, FormError, TextArea, TextInput } from './fields.jsx'
import { Button } from './ui.jsx'
import { EMPTY_ITEM, requirementFromForm, requirementProblems, requirementToForm } from '../lib/requirements.js'
import { ESTIMATE_UNITS, ITEM_CATEGORIES } from '../lib/validateEstimate.js'

const CATEGORY_LABELS = Object.values(ITEM_CATEGORIES)
const categoryKey = (label) => Object.keys(ITEM_CATEGORIES).find((key) => ITEM_CATEGORIES[key] === label)
const cell =
  'h-10 w-full rounded-lg border bg-white px-3 text-sm outline-none focus:border-action focus:ring-2 focus:ring-action/30'

/**
 * `onSave(body)` sends the requirement and may throw an ApiError with field messages.
 * `estimations` are the project's latest estimations, which can fill in the items.
 */
export default function RequirementForm({ requirement, project, estimations = [], submitLabel, onSave, onCancel }) {
  const [form, setForm] = useState(() => requirementToForm(requirement, project))
  const [submitted, setSubmitted] = useState(false)
  const [serverErrors, setServerErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)
  const problems = requirementProblems(form)
  const error = (name) => (submitted ? problems[name] : undefined) ?? serverErrors[name]

  const set = (name, value) => {
    setForm((prev) => ({ ...prev, [name]: value }))
    setServerErrors((prev) => ({ ...prev, [name]: undefined }))
  }
  const setItem = (index, name, value) => {
    set('items', form.items.map((item, i) => (i === index ? { ...item, [name]: value } : item)))
    setServerErrors((prev) => ({ ...prev, [`items.${index}.${name}`]: undefined }))
  }
  const fillFrom = (estimationId) => {
    const estimation = estimations.find((e) => String(e.id) === estimationId)
    if (!estimation) return
    set('items', estimation.items.map(({ name, category, quantity, unit }) => ({ name, category, quantity: String(quantity), unit })))
    if (!form.title.trim()) set('title', `${project.name} - ${estimation.title}`)
  }

  const submit = async (event) => {
    event.preventDefault()
    setSubmitted(true)
    setFormError('')
    if (Object.keys(problems).length) {
      setFormError('Please fix the highlighted fields.')
      return
    }
    setSaving(true)
    try {
      await onSave(requirementFromForm(form))
    } catch (problem) {
      setServerErrors(problem.fields ?? {})
      setFormError(problem.message)
      setSaving(false)
    }
  }

  return (
    <form noValidate onSubmit={submit} className="grid gap-5">
      <div className="grid gap-5 md:grid-cols-2">
        <TextInput id="title" label="Title" required value={form.title} error={error('title')}
          placeholder="Ground floor slab materials" onChange={(e) => set('title', e.target.value)} />
        <TextInput id="area" label="Delivery area" required value={form.area} error={error('area')}
          hint="Where sellers deliver, such as Mirpur or Dhanmondi." onChange={(e) => set('area', e.target.value)} />
        <DateInput id="neededBy" label="Needed by" value={form.neededBy} error={error('neededBy')}
          hint="Optional." setValue={(value) => set('neededBy', value)} onChange={(e) => set('neededBy', e.target.value)} />
        <TextArea id="description" label="Notes for sellers" value={form.description} error={error('description')}
          placeholder="Delivery times, brands you prefer…" onChange={(e) => set('description', e.target.value)} />
      </div>

      <fieldset className="min-w-0">
        <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
          <legend className="text-base font-semibold">Materials needed</legend>
          {estimations.length > 0 && (
            <label className="flex items-center gap-2 text-sm">
              <span className="text-muted">Fill from estimation</span>
              <select value="" onChange={(e) => fillFrom(e.target.value)} className={`${cell} w-auto border-line`}>
                <option value="" disabled>Choose…</option>
                {estimations.map((e) => (
                  <option key={e.id} value={e.id}>{e.title} ({e.items.length} items)</option>
                ))}
              </select>
            </label>
          )}
        </div>
        {error('items') && <p role="alert" className="mb-2 text-[13px] text-danger-text">{error('items')}</p>}
        <div className="overflow-x-auto rounded-lg border border-line">
          <table className="w-full min-w-[640px] text-sm">
            <thead className="bg-gray-50 text-left text-[13px] text-muted">
              <tr>
                <th className="px-3 py-2 font-medium">Item</th>
                <th className="w-44 px-3 py-2 font-medium">Category</th>
                <th className="w-32 px-3 py-2 font-medium">Quantity</th>
                <th className="w-28 px-3 py-2 font-medium">Unit</th>
                <th className="w-12 px-3 py-2"><span className="sr-only">Remove</span></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {form.items.map((item, index) => {
                const rowError = (name) => error(`items.${index}.${name}`)
                const border = (name) => (rowError(name) ? 'border-danger' : 'border-line')
                const problemsHere = ['name', 'category', 'quantity', 'unit'].map(rowError).filter(Boolean)
                return (
                  <tr key={index} className="align-top">
                    <td className="px-3 py-2">
                      <input aria-label={`Item ${index + 1} name`} value={item.name} className={`${cell} ${border('name')}`}
                        aria-invalid={Boolean(rowError('name'))} onChange={(e) => setItem(index, 'name', e.target.value)} />
                      {problemsHere.length > 0 && (
                        <p role="alert" className="mt-1 text-[12px] text-danger-text">{problemsHere.join(' ')}</p>
                      )}
                    </td>
                    <td className="px-3 py-2">
                      <select aria-label={`Item ${index + 1} category`} value={ITEM_CATEGORIES[item.category] ?? ''}
                        className={`${cell} ${border('category')}`} onChange={(e) => setItem(index, 'category', categoryKey(e.target.value))}>
                        {CATEGORY_LABELS.map((label) => <option key={label}>{label}</option>)}
                      </select>
                    </td>
                    <td className="px-3 py-2">
                      <input aria-label={`Item ${index + 1} quantity`} inputMode="decimal" value={item.quantity}
                        className={`${cell} ${border('quantity')}`} aria-invalid={Boolean(rowError('quantity'))}
                        onChange={(e) => setItem(index, 'quantity', e.target.value)} />
                    </td>
                    <td className="px-3 py-2">
                      <select aria-label={`Item ${index + 1} unit`} value={item.unit} className={`${cell} ${border('unit')}`}
                        onChange={(e) => setItem(index, 'unit', e.target.value)}>
                        {ESTIMATE_UNITS.map((unit) => <option key={unit}>{unit}</option>)}
                      </select>
                    </td>
                    <td className="px-3 py-2">
                      <button type="button" aria-label={`Remove item ${index + 1}`} disabled={form.items.length === 1}
                        onClick={() => set('items', form.items.filter((_, i) => i !== index))}
                        className="flex size-10 items-center justify-center rounded-lg text-muted hover:bg-red-50 hover:text-danger disabled:opacity-40">
                        <Trash2 size={16} aria-hidden="true" />
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        <div className="mt-3">
          <Button variant="secondary" icon={Plus} onClick={() => set('items', [...form.items, { ...EMPTY_ITEM }])}>
            Add item
          </Button>
        </div>
      </fieldset>

      <FormError message={formError} />
      <div className="flex flex-wrap justify-end gap-3">
        {onCancel && <Button variant="secondary" onClick={onCancel}>Cancel</Button>}
        <Button type="submit" disabled={saving}>{saving ? 'Saving…' : submitLabel}</Button>
      </div>
    </form>
  )
}

