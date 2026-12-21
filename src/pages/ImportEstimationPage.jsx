import { useRef, useState } from 'react'
import { Plus, Save, Trash2 } from 'lucide-react'
import { Navigate, useNavigate, useParams } from 'react-router'
import { FormError } from '../components/fields.jsx'
import { Button, Card, PageHeader } from '../components/ui.jsx'
import { plural } from '../lib/dates.js'
import {
  ESTIMATE_UNITS,
  ITEM_CATEGORIES,
  parseQuantity,
  rowProblems as validateRow,
  titleProblem,
} from '../lib/validateEstimate.js'
import { useStore } from '../store.jsx'

const MAX_ESTIMATE_ITEMS = 500
const DEFAULT_ITEMS = [
  ['Portland Composite Cement (50 kg)', 'raw_material', 'bag'],
  ['Deformed Steel Rod (10 mm)', 'raw_material', 'ton'],
  ['Deformed Steel Rod (12 mm)', 'raw_material', 'ton'],
  ['Deformed Steel Rod (16 mm)', 'raw_material', 'ton'],
  ['Deformed Steel Rod (20 mm)', 'raw_material', 'ton'],
  ['First Class Bricks', 'raw_material', 'piece'],
  ['Coarse Sand', 'raw_material', 'cft'],
  ['Fine Sand', 'raw_material', 'cft'],
  ['Stone Chips (3/4 inch)', 'raw_material', 'cft'],
  ['Ceramic Wash Basin', 'sanitaryware', 'piece'],
  ['Commode', 'sanitaryware', 'piece'],
  ['Basin Mixer Tap', 'sanitaryware', 'piece'],
  ['uPVC Water Pipe (1 inch)', 'sanitaryware', 'piece'],
  ['Pipe Fittings', 'sanitaryware', 'piece'],
]

const inputClass = (invalid) =>
  `h-11 w-full border-0 bg-transparent px-3 text-sm outline-none focus:bg-orange-50/50 focus:ring-2 focus:ring-inset focus:ring-action ${
    invalid ? 'bg-red-50 text-danger-text' : ''
  }`

function rowIssues(row) {
  return { ...validateRow(row), ...row.serverProblems }
}

function Spreadsheet({ rows, showValidation, onEdit, onRemove }) {
  return (
    <div className="max-h-[640px] overflow-auto">
      <table className="w-full min-w-[760px] table-fixed border-collapse text-sm">
        <colgroup>
          <col className="w-12" />
          <col />
          <col className="w-48" />
          <col className="w-36" />
          <col className="w-36" />
          <col className="w-14" />
        </colgroup>
        <thead className="sticky top-0 z-[1] bg-gray-50">
          <tr>
            {['#', 'Material Name', 'Category', 'Unit', 'Quantity *', ''].map((label, index) => (
              <th
                key={label || 'actions'}
                scope="col"
                className={`border border-line px-3 py-3 text-left text-xs font-semibold tracking-wide text-muted uppercase ${
                  index === 0 || index === 5 ? 'text-center' : ''
                }`}
              >
                {label || <span className="sr-only">Actions</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => {
            const issues = showValidation ? rowIssues(row) : row.serverProblems
            const problemId = `estimate-row-${row.key}-issues`
            const field = (name) => ({
              'aria-invalid': Boolean(issues[name]),
              'aria-describedby': issues[name] ? `${problemId}-${name}` : undefined,
            })
            const issueNote = (name) =>
              issues[name] ? (
                <p id={`${problemId}-${name}`} className="px-3 pb-2 text-[11px] leading-4 text-danger-text">
                  {issues[name]}
                </p>
              ) : null
            return (
              <tr key={row.key} className="bg-white">
                <td className="border border-line bg-gray-50 px-2 py-2 text-center text-xs text-muted">
                  {index + 1}
                </td>
                <td className="border border-line p-0">
                  <input
                    aria-label={`Material name, row ${index + 1}`}
                    value={row.name}
                    onChange={(event) => onEdit(row.key, 'name', event.target.value)}
                    className={inputClass(Boolean(issues.name))}
                    {...field('name')}
                  />
                  {issueNote('name')}
                </td>
                <td className="border border-line p-0">
                  <select
                    aria-label={`Category, row ${index + 1}`}
                    value={row.category}
                    onChange={(event) => onEdit(row.key, 'category', event.target.value)}
                    className={inputClass(Boolean(issues.category))}
                    {...field('category')}
                  >
                    {Object.entries(ITEM_CATEGORIES).map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                  {issueNote('category')}
                </td>
                <td className="border border-line p-0">
                  <input
                    aria-label={`Unit, row ${index + 1}`}
                    list="estimate-unit-options"
                    value={row.unit}
                    onChange={(event) => onEdit(row.key, 'unit', event.target.value)}
                    className={inputClass(Boolean(issues.unit))}
                    {...field('unit')}
                  />
                  {issueNote('unit')}
                </td>
                <td className="border border-line p-0">
                  <input
                    aria-label={`Quantity, row ${index + 1}`}
                    inputMode="decimal"
                    value={row.quantity}
                    onChange={(event) => onEdit(row.key, 'quantity', event.target.value)}
                    className={inputClass(Boolean(issues.quantity))}
                    {...field('quantity')}
                  />
                  {issueNote('quantity')}
                </td>
                <td className="border border-line px-1 py-1 text-center">
                  <button
                    type="button"
                    onClick={() => onRemove(row.key)}
                    aria-label={`Delete row ${index + 1}`}
                    title="Delete row"
                    className="rounded p-2 text-muted hover:bg-red-50 hover:text-danger-text focus-visible:outline-2 focus-visible:outline-action"
                  >
                    <Trash2 size={16} aria-hidden="true" />
                  </button>
                </td>
              </tr>
            )
          })}
          {rows.length === 0 && (
            <tr>
              <td colSpan={6} className="border border-line px-4 py-10 text-center text-muted">
                No materials yet. Add a row to get started.
              </td>
            </tr>
          )}
        </tbody>
      </table>
      <datalist id="estimate-unit-options">
        {ESTIMATE_UNITS.map((unit) => (
          <option key={unit} value={unit} />
        ))}
      </datalist>
      {showValidation && rows.some((row) => Object.keys(rowIssues(row)).length > 0) && (
        <p className="border-x border-b border-line bg-red-50 px-4 py-3 text-sm text-danger-text">
          Complete each highlighted cell. Supported units: {ESTIMATE_UNITS.join(', ')}.
        </p>
      )}
    </div>
  )
}

export default function ImportEstimationPage() {
  const { id } = useParams()
  const { projects, request, refreshProject } = useStore()
  const navigate = useNavigate()
  const project = projects.find((item) => item.id === id)
  const nextRowKey = useRef(DEFAULT_ITEMS.length)
  const [rows, setRows] = useState(() =>
    DEFAULT_ITEMS.map(([name, category, unit], index) => ({
      key: String(index),
      name,
      category,
      unit,
      quantity: '',
      serverProblems: {},
    })),
  )
  const [title, setTitle] = useState('')
  const [titleTouched, setTitleTouched] = useState(false)
  const [showValidation, setShowValidation] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  if (!project) return <Navigate to="/projects" replace />
  if (project.status === 'Closed') return <Navigate to={`/projects/${id}`} replace />
  const base = `/projects/${encodeURIComponent(id)}`
  const rowProblemCount = rows.filter((row) => Object.keys(rowIssues(row)).length > 0).length
  const titleError = titleTouched ? titleProblem(title) : ''

  const edit = (key, field, value) =>
    setRows((current) =>
      current.map((row) =>
        row.key === key ? { ...row, [field]: value, serverProblems: {} } : row,
      ),
    )

  const addRow = () => {
    if (rows.length >= MAX_ESTIMATE_ITEMS) return
    const key = String(nextRowKey.current++)
    setRows((current) => [
      ...current,
      { key, name: '', category: 'raw_material', unit: '', quantity: '', serverProblems: {} },
    ])
  }

  const save = async () => {
    setTitleTouched(true)
    setShowValidation(true)
    setError('')
    const invalidTitle = titleProblem(title)
    if (invalidTitle || rowProblemCount || !rows.length) {
      setError(
        !rows.length
          ? 'Add at least one material before saving.'
          : rowProblemCount
            ? `Complete or delete the ${plural(rowProblemCount, 'row')} with missing or invalid values.`
            : invalidTitle,
      )
      return
    }

    setBusy(true)
    try {
      const items = rows.map((row) => ({
        name: row.name.trim(),
        category: row.category,
        quantity: parseQuantity(row.quantity),
        unit: row.unit,
      }))
      const saved = await request('POST', `${base}/estimations`, { title: title.trim(), items })
      refreshProject(saved.project)
      navigate(`${base}/cost`, { state: { imported: saved.title } })
    } catch (problem) {
      setError(problem.message)
      const fields = problem.fields ?? {}
      setRows((current) =>
        current.map((row, index) => {
          const serverProblems = {}
          for (const field of ['name', 'category', 'quantity', 'unit']) {
            if (fields[`items.${index}.${field}`]) serverProblems[field] = fields[`items.${index}.${field}`]
          }
          return { ...row, serverProblems }
        }),
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHeader
        crumbs={[
          { label: 'Projects', to: '/projects' },
          { label: project.name, to: base },
          { label: 'Import estimation' },
        ]}
        title="Import estimation"
        subtitle="Enter your materials in the editable spreadsheet. Nothing is saved until you choose Save estimation."
      />
      <Card>
        <div className="flex flex-wrap items-end justify-between gap-4 border-b border-line p-5 sm:p-6">
          <div className="w-full max-w-md">
            <label htmlFor="estimation-title" className="mb-2 block text-sm font-medium">
              Estimation title *
            </label>
            <input
              id="estimation-title"
              value={title}
              maxLength={100}
              onChange={(event) => setTitle(event.target.value)}
              onBlur={() => setTitleTouched(true)}
              aria-invalid={Boolean(titleError)}
              aria-describedby={titleError ? 'estimation-title-error' : undefined}
              className={`h-11 w-full rounded-lg border bg-white px-3 text-sm outline-none focus:ring-2 ${
                titleError
                  ? 'border-danger focus:ring-danger/30'
                  : 'border-line focus:border-action focus:ring-action/30'
              }`}
            />
            {titleError && (
              <p id="estimation-title-error" className="mt-1.5 text-[13px] text-danger-text">
                {titleError}
              </p>
            )}
          </div>
          <p role="status" className="text-sm text-muted">
            <span className="font-semibold text-ink">{plural(rows.length, 'material')}</span>
            {' · '}
            {rows.length < MAX_ESTIMATE_ITEMS
              ? `up to ${MAX_ESTIMATE_ITEMS} per estimation`
              : 'maximum row count reached'}
            {showValidation && rowProblemCount > 0 && (
              <span className="text-danger-text"> · {rowProblemCount} need attention</span>
            )}
          </p>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-gray-50 px-5 py-3 sm:px-6">
          <p className="text-sm text-muted">Quantity is required to calculate expected material costs.</p>
          <Button
            variant="secondary"
            icon={Plus}
            disabled={rows.length >= MAX_ESTIMATE_ITEMS}
            onClick={addRow}
          >
            Add row
          </Button>
        </div>

        <Spreadsheet
          rows={rows}
          showValidation={showValidation}
          onEdit={edit}
          onRemove={(key) => setRows((current) => current.filter((row) => row.key !== key))}
        />

        <div className="flex flex-wrap items-center justify-between gap-4 rounded-b-xl bg-gray-50 px-5 py-5 sm:px-6">
          <p className="text-sm text-muted">Saved estimations appear on the Expected Cost page.</p>
          <div className="flex flex-wrap gap-3">
            <Button variant="secondary" to={base}>
              Cancel
            </Button>
            <Button icon={Save} disabled={busy} onClick={save}>
              {busy ? 'Saving…' : 'Save estimation'}
            </Button>
          </div>
          <div className="w-full">
            <FormError message={error} />
          </div>
        </div>
      </Card>
    </>
  )
}
