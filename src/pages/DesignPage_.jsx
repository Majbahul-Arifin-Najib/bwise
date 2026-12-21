import { Component, lazy, Suspense, useState } from 'react'
import { AppWindow, Box, CircleCheck, CircleX, DoorOpen, Grid2x2, Info, Ruler, Sparkles, TriangleAlert } from 'lucide-react'
import { Link, Navigate, useParams } from 'react-router'
import FloorPlanCad from '../components/FloorPlanCad_.jsx'
import { FormError, SelectInput, TextArea, TextInput } from '../components/fields.jsx'
import LoadState from '../components/LoadState.jsx'
import { Button, Card, PageHeader, StatCard, TableHead, WithSidebar } from '../components/ui.jsx'
import { formatDateTime } from '../lib/dates.js'
import { marketplaceSearch, USE_LABELS } from '../lib/design_.js'
import { formatNumber } from '../lib/numbers.js'
import { useLoad } from '../lib/useLoad.js'
import { useStore } from '../store.jsx'

// three.js is large, so it only loads when a design is shown.
const DesignViewer3D = lazy(() => import('../components/DesignViewer3D_.jsx'))

/** If the 3D view cannot load (offline, or no WebGL), the rest of the page keeps working. */
class ViewerBoundary extends Component {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (this.state.failed) {
      return (
        <p role="alert" className="px-6 py-16 text-center text-muted">
          The 3D view could not load in this browser. The plan, rooms and materials below still work.
        </p>
      )
    }
    return this.props.children
  }
}

const DEFAULT_BRIEF = {
  width: '30',
  depth: '50',
  floors: '2',
  flatsPerFloor: '1',
  bedrooms: '3',
  baths: '2',
  carSpaces: '1',
  roadSide: 'south',
  study: false,
  prayer: false,
  guest: false,
  parentsBedroom: false,
  servant: false,
  notes: '',
}
const EXTRAS = [
  ['study', 'A study'],
  ['prayer', 'A prayer room'],
  ['guest', 'A guest room'],
  ['parentsBedroom', "A parents' bedroom on the ground floor"],
  ['servant', "A servant's room"],
]
const NUMBERS = ['width', 'depth', 'floors', 'flatsPerFloor', 'bedrooms', 'baths', 'carSpaces']
const range = (from, to) => Array.from({ length: to - from + 1 }, (_, i) => String(from + i))
const CHECK_STYLES = {
  ok: [CircleCheck, 'text-green-700'],
  no: [CircleX, 'text-danger-text'],
  warn: [TriangleAlert, 'text-yellow-700'],
  info: [Info, 'text-blue-700'],
}

const asForm = (brief) =>
  Object.fromEntries(Object.entries({ ...DEFAULT_BRIEF, ...brief }).map(([k, v]) => [k, typeof v === 'number' ? String(v) : v]))

function toBrief(form) {
  const brief = { ...form, notes: form.notes.trim() }
  for (const key of NUMBERS) {
    const text = String(form[key]).trim()
    brief[key] = text === '' || Number.isNaN(Number(text)) ? text : Number(text)
  }
  return brief
}

const sameBrief = (a, b) => JSON.stringify(Object.keys(DEFAULT_BRIEF).map((k) => a[k])) === JSON.stringify(Object.keys(DEFAULT_BRIEF).map((k) => b[k]))

function Section({ title, action, children, className = '' }) {
  return (
    <Card className={className}>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-6 py-4">
        <h2 className="text-lg font-semibold">{title}</h2>
        {action}
      </div>
      {children}
    </Card>
  )
}

function BriefForm({ form, setForm, errors, busy, changed, hasResult, onSubmit }) {
  const field = (name) => ({
    id: `brief-${name}`,
    value: form[name],
    error: errors[name],
    onChange: (event) => setForm({ ...form, [name]: event.target.value }),
  })
  return (
    <Section title="Design brief">
      <form
        className="grid gap-5 p-6"
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          onSubmit()
        }}
      >
        <div className="grid grid-cols-2 gap-4">
          <TextInput label="Width (ft)" required inputMode="decimal" hint="Along the road, 20 to 100" {...field('width')} />
          <TextInput label="Depth (ft)" required inputMode="decimal" hint="Front to back, 20 to 100" {...field('depth')} />
          <SelectInput label="Floors" required options={range(1, 6)} {...field('floors')} />
          <SelectInput label="Flats per floor" required options={range(1, 2)} {...field('flatsPerFloor')} />
          <SelectInput label="Bedrooms per flat" required options={range(1, 5)} {...field('bedrooms')} />
          <SelectInput label="Baths per flat" required options={range(1, 5)} {...field('baths')} />
          <SelectInput label="Car spaces" required options={range(0, 6)} {...field('carSpaces')} />
          <SelectInput label="Road side" required options={['north', 'south', 'east', 'west']} {...field('roadSide')} />
        </div>
        <fieldset>
          <legend className="mb-2 text-sm font-medium">Also include</legend>
          <div className="grid gap-2">
            {EXTRAS.map(([name, label]) => (
              <label key={name} className="flex items-center gap-3 text-[15px]">
                <input
                  type="checkbox"
                  checked={form[name]}
                  onChange={(event) => setForm({ ...form, [name]: event.target.checked })}
                  className="size-4 accent-action"
                />
                {label}
              </label>
            ))}
          </div>
          {EXTRAS.map(([name]) => errors[name] && <p key={name} className="mt-1.5 text-[13px] text-danger-text">{errors[name]}</p>)}
        </fieldset>
        <TextArea
          label="Notes"
          hint={`${500 - form.notes.length} characters left. For example: a bigger kitchen, or the master bedroom at the back.`}
          maxLength={500}
          {...field('notes')}
        />
        {changed && hasResult && (
          <p role="status" className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-yellow-900">
            You changed the brief, suggest again to see a design for it.
          </p>
        )}
        <Button type="submit" icon={Sparkles} disabled={busy}>
          {busy ? 'Designing…' : hasResult ? 'Suggest a new design' : 'Suggest a design'}
        </Button>
      </form>
    </Section>
  )
}

function Checks({ checks }) {
  const counted = checks.filter((c) => c.state !== 'info')
  const met = counted.filter((c) => c.state === 'ok').length
  return (
    <Section
      title="Matches your brief"
      action={
        <span
          className={`rounded-full px-2.5 py-1 text-[13px] font-semibold ${
            met === counted.length ? 'bg-green-100 text-green-800' : 'bg-amber-100 text-yellow-800'
          }`}
        >
          {met} of {counted.length} met
        </span>
      }
    >
      <ul className="grid gap-4 p-6">
        {checks.map((check, k) => {
          const [Icon, tone] = CHECK_STYLES[check.state]
          return (
            <li key={k} className="flex gap-3">
              <Icon size={20} className={`mt-0.5 shrink-0 ${tone}`} aria-label={check.state === 'ok' ? 'Met' : check.state === 'no' ? 'Not met' : check.state === 'warn' ? 'Warning' : 'Note'} />
              <div className="min-w-0">
                <p className="text-sm font-medium">{check.title}</p>
                {check.detail && <p className="text-[13px] break-words text-muted">{check.detail}</p>}
              </div>
            </li>
          )
        })}
      </ul>
    </Section>
  )
}

function Result({ result, project, view, setView, selection, setSelection }) {
  const { geometry } = result
  const planFloor = view === 'all' ? selection.floor : view
  const floor = geometry.floors[planFloor]
  const cell = 'px-6 py-3 align-top'
  const select = (floorIndex, room) => setSelection({ floor: floorIndex, room })
  const tabs = [['all', 'All floors'], ...geometry.floors.map((f) => [f.level, f.name])]

  return (
    <div className="grid grid-cols-1 gap-6">
      <div className="grid gap-4 sm:grid-cols-2 2xl:grid-cols-4 2xl:gap-6">
        <StatCard icon={Grid2x2} label="Built Area" value={`${formatNumber(geometry.totals.builtArea)} sqft`} note={`${geometry.floors.length} floors of ${formatNumber(geometry.width * geometry.depth)} sqft`} />
        <StatCard icon={Box} label="Rooms" value={geometry.totals.rooms} note="On all floors" />
        <StatCard icon={DoorOpen} label="Doors" value={geometry.totals.doors} note="Plus arches and gates" />
        <StatCard icon={AppWindow} label="Windows" value={geometry.totals.windows} note="Plus bath vents" />
      </div>

      <Section
        title="3D model"
        action={
          <div className="flex flex-wrap gap-1" role="group" aria-label="Floor">
            {tabs.map(([value, label]) => (
              <button
                key={value}
                type="button"
                aria-pressed={view === value}
                onClick={() => {
                  setView(value)
                  if (value !== 'all') setSelection({ floor: value, room: null })
                }}
                className={`h-9 rounded-lg px-3 text-sm font-medium focus-visible:outline-2 focus-visible:outline-action ${
                  view === value ? 'bg-ink text-white' : 'hover:bg-gray-100'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        }
      >
        <ViewerBoundary>
          <Suspense fallback={<p className="px-6 py-16 text-center text-muted" role="status">Loading the 3D view…</p>}>
            <DesignViewer3D geometry={geometry} view={view} selection={selection} onSelect={select} />
          </Suspense>
        </ViewerBoundary>
      </Section>

      <FloorPlanCad
        geometry={geometry}
        floorIndex={planFloor}
        selectedRoom={selection.floor === planFloor ? selection.room : null}
        onSelectRoom={(room) => select(planFloor, room)}
        project={project}
        dxfHref={`/api/projects/${encodeURIComponent(project.id)}/design/dxf?floor=${planFloor + 1}`}
      />

      <Section title={`Rooms on the ${floor.name.toLowerCase()}`}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-sm">
            <TableHead columns={['Room', 'Type', 'Clear size', 'Grid size', 'Clear area']} />
            <tbody>
              {floor.rooms.map((room) => {
                const isSelected = selection.floor === planFloor && selection.room === room.index
                return (
                  <tr key={room.index} className={`border-b border-line ${isSelected ? 'bg-action-soft' : 'hover:bg-gray-50'}`}>
                    <td className={cell}>
                      <button
                        type="button"
                        aria-pressed={isSelected}
                        onClick={() => select(planFloor, room.index)}
                        className="font-semibold text-action hover:underline focus-visible:outline-2 focus-visible:outline-action"
                      >
                        {room.name}
                      </button>
                    </td>
                    <td className={cell}>{USE_LABELS[room.use]}</td>
                    <td className={`${cell} whitespace-nowrap`}>{room.clear.text}</td>
                    <td className={`${cell} whitespace-nowrap text-muted`}>{room.grid}</td>
                    <td className={`${cell} whitespace-nowrap`}>{formatNumber(room.clear.area)} sqft</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        <p className="px-6 py-3 text-[13px] text-muted">
          Clear size is inside the walls (10&quot; outer, 5&quot; inner). Grid size is measured to the middle of the walls.
        </p>
      </Section>

      <Section title="Material quantities">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-sm">
            <TableHead columns={['Item', 'Quantity', 'How it was worked out', 'Actions']} />
            <tbody>
              {geometry.materials.map((row) => (
                <tr key={row.item} className="border-b border-line">
                  <td className={`${cell} font-semibold`}>{row.item}</td>
                  <td className={`${cell} whitespace-nowrap`}>
                    {formatNumber(row.quantity)} {row.unit}
                  </td>
                  <td className={`${cell} text-muted`}>{row.note}</td>
                  <td className={`${cell} text-right`}>
                    <Link to={marketplaceSearch(row.search)} className="font-semibold whitespace-nowrap text-action hover:underline">
                      Compare prices
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="px-6 py-3 text-[13px] text-muted">
          Worked out by BuildWise from the walls and rooms above, not by the AI. Rough figures for planning only.
        </p>
      </Section>
    </div>
  )
}

export default function DesignPage() {
  const { id } = useParams()
  const { projects, request } = useStore()
  const base = `/projects/${encodeURIComponent(id)}`
  const saved = useLoad(`${base}/design`)
  const [draft, setDraft] = useState(null)
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [view, setView] = useState(0)
  const [selection, setSelection] = useState({ floor: 0, room: null })

  const project = projects.find((p) => p.id === id)
  if (!project) return <Navigate to="/projects" replace />

  const result = saved.data?.latest
  const form = draft ?? asForm(result?.brief ?? {})
  const changed = Boolean(result) && !sameBrief(toBrief(form), result.brief)

  const suggest = async () => {
    setBusy(true)
    setError('')
    setErrors({})
    try {
      const answer = await request('POST', `${base}/design`, toBrief(form))
      saved.setData(answer)
      setDraft(null)
      setView(0)
      setSelection({ floor: 0, room: null })
    } catch (problem) {
      setError(problem.message)
      setErrors(problem.fields ?? {})
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHeader
        crumbs={[{ label: 'Projects', to: '/projects' }, { label: project.name, to: base }, { label: 'AI 3D design suggestion' }]}
        title="AI 3D design suggestion"
        subtitle="Describe the building. AI suggests a layout, and BuildWise checks it and works out the sizes and materials."
      />
      <div role="note" className="mb-6 flex gap-3 rounded-xl border border-amber-200 bg-amber-50 px-5 py-4 text-sm text-yellow-900">
        <Info size={20} className="mt-0.5 shrink-0" aria-hidden="true" />
        <p>
          <span className="font-semibold">Review this before you build anything.</span> The layout is a concept suggested by
          AI. It is not a structural design and is not approved by RAJUK. Have an architect and an engineer check it.
        </p>
      </div>
      <WithSidebar
        aside={
          <>
            <BriefForm
              form={form}
              setForm={setDraft}
              errors={errors}
              busy={busy}
              changed={changed}
              hasResult={Boolean(result)}
              onSubmit={suggest}
            />
            {result && <Checks checks={result.checks} />}
            {result?.why.length > 0 && (
              <Section title="Why this layout">
                <ul className="grid list-disc gap-2 py-5 pr-6 pl-11 text-[15px]">
                  {result.why.map((reason, k) => (
                    <li key={k}>{reason}</li>
                  ))}
                </ul>
                <p className="border-t border-line px-6 py-3 text-[13px] text-muted">
                  Suggested by AI ({result.model}) on {formatDateTime(result.createdAt)}.
                </p>
              </Section>
            )}
          </>
        }
      >
        <div className="grid min-w-0 grid-cols-1 gap-6">
          {busy && (
            <p role="status" className="flex items-center gap-2 rounded-lg border border-line bg-white px-4 py-3 text-sm text-muted">
              <Ruler size={18} aria-hidden="true" /> Designing. The AI drafts a layout and BuildWise checks it, sending
              mistakes back to be fixed. This can take a few minutes.
            </p>
          )}
          <FormError message={error || saved.error} />
          {!saved.data && !saved.error ? (
            <LoadState />
          ) : result ? (
            <Result
              result={result}
              project={project}
              view={view}
              setView={setView}
              selection={selection}
              setSelection={setSelection}
            />
          ) : (
            saved.data && (
              <Card className="flex flex-col items-center px-6 py-16 text-center">
                <Box size={44} className="text-muted" aria-hidden="true" />
                <h2 className="mt-5 text-xl font-bold">No design yet</h2>
                <p className="mt-2 max-w-xl text-muted">
                  Fill in the brief and choose Suggest a design. BuildWise sends the brief to Claude, an AI model by
                  Anthropic, which suggests where the rooms, doors and windows go. BuildWise then checks the layout and
                  works out the walls, sizes, furniture and materials itself, and shows it in 3D and as a CAD plan.
                </p>
              </Card>
            )
          )}
        </div>
      </WithSidebar>
    </>
  )
}
