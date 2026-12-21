import { useState } from 'react'
import { Box, Calculator, Calendar, ChevronRight, CircleCheck, ClipboardList, Clock, FileSpreadsheet, Handshake, House, Lock, MapPin, Pencil, Sparkles, Wallet } from 'lucide-react'
import { Link, Navigate, useParams } from 'react-router'
import CloseProjectDialog from '../components/CloseProjectDialog.jsx'
import { Badge, Button, Card, IconBox, PageHeader, StatCard, WithSidebar } from '../components/ui.jsx'
import { daysBetween, formatDate, formatDuration, plural, todayISO } from '../lib/dates.js'
import { formatBDT } from '../lib/numbers.js'
import { siteLabel } from '../lib/records.js'
import { useStore } from '../store.jsx'

const ACTIVITY_DOTS = {
  status: 'bg-action',
  edit: 'bg-ink',
  created: 'bg-green-600',
  closed: 'bg-danger',
}

function CardTitle({ title, action }) {
  return (
    <div className="flex items-center justify-between border-b border-line px-6 py-4">
      <h2 className="text-lg font-semibold">{title}</h2>
      {action}
    </div>
  )
}

function Facts({ items, className }) {
  return (
    <dl className={`grid gap-x-6 gap-y-5 ${className}`}>
      {items.map(([label, value]) => (
        <div key={label}>
          <dt className="text-[13px] text-muted">{label}</dt>
          <dd className="mt-1 text-[15px] font-medium break-words">{value}</dd>
        </div>
      ))}
    </dl>
  )
}

/** Links to the estimation and buying tools for this project. */
function PurchasingCard({ id, isClosed }) {
  const tools = [
    !isClosed && [FileSpreadsheet, 'Import estimation', 'Enter materials in a spreadsheet', 'import'],
    [Calculator, 'Expected cost', 'Your estimation priced with marketplace products', 'cost'],
    [Sparkles, 'AI budget suggestion', 'Where the money goes and how to save', 'advice'],
    [ClipboardList, 'Material requirements', 'Publish what you need so sellers can offer', 'requirements'],
    [Handshake, 'Offers & orders', 'Price offers from sellers and your orders', 'offers'],
  ].filter(Boolean)
  return (
    <Card>
      <CardTitle title="Materials & purchasing" />
      <ul className="grid gap-px overflow-hidden rounded-b-xl bg-line sm:grid-cols-2">
        {tools.map(([icon, title, text, path]) => (
          <li key={path} className="bg-white">
            <Link
              to={`/projects/${id}/${path}`}
              className="flex h-full items-center gap-4 px-6 py-5 hover:bg-gray-50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-action"
            >
              <IconBox icon={icon} size={40} />
              <span className="min-w-0 flex-1">
                <span className="block text-[15px] font-semibold">{title}</span>
                <span className="block text-[13px] text-muted">{text}</span>
              </span>
              <ChevronRight size={18} className="shrink-0 text-muted" aria-hidden="true" />
            </Link>
          </li>
        ))}
      </ul>
    </Card>
  )
}

/** Decorative map from the design; it does not show the real place. */
function MapSketch({ label }) {
  const block = 'bg-[#e8eef2]'
  return (
    <div className="relative grid h-44 grid-cols-3 grid-rows-[1fr_2fr_2fr_1.5fr] gap-2 overflow-hidden rounded-lg bg-white">
      {Array.from({ length: 12 }, (_, i) => (
        <span key={i} className={block} />
      ))}
      <span className="absolute top-[52%] left-[38%] h-[26%] w-[29%] rounded-sm bg-[#d1e7d6]" />
      <MapPin size={32} aria-hidden="true" className="absolute top-[22%] left-1/2 -translate-x-1/2 fill-white text-action" />
      <span className="absolute bottom-2 left-3 max-w-[90%] truncate rounded-md bg-white px-2 py-1 text-xs font-medium">
        {label}
      </span>
    </div>
  )
}

export default function ProjectDetailsPage() {
  const { id } = useParams()
  const { projects, closeProject } = useStore()
  const [closing, setClosing] = useState(false)

  const project = projects.find((p) => p.id === id)
  if (!project) return <Navigate to="/projects" replace />

  const isClosed = project.status === 'Closed'
  const editPath = `/projects/${id}/edit`
  const today = todayISO()
  const start = formatDate(project.startDate)
  const end = formatDate(project.endDate)
  const totalDays = daysBetween(project.startDate, project.endDate)
  const elapsedDays = Math.min(Math.max(daysBetween(project.startDate, today), 0), totalDays)
  const percent = Math.round((elapsedDays / totalDays) * 100)
  const remainingDays = Math.max(daysBetween(today, project.endDate), 0)
  const site = siteLabel(project)

  return (
    <>
      <PageHeader
        crumbs={[{ label: 'Projects', to: '/projects' }, { label: project.name }]}
        title={project.name}
        badge={project.status}
        subtitle={
          <div className="flex flex-wrap gap-x-5 gap-y-1 text-[15px]">
            <span>{project.id}</span>
            <span className="inline-flex items-center gap-1.5">
              <House size={16} aria-hidden="true" /> {project.type}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <MapPin size={16} aria-hidden="true" /> {site}, {project.district}
            </span>
          </div>
        }
        actions={
          <>
            <Button variant="secondary" to={`/projects/${id}/cost`} icon={Calculator}>
              Expected Cost
            </Button>
            <Button variant="secondary" to={`/projects/${id}/design`} icon={Box}>
              AI 3D Design
            </Button>
            {!isClosed && (
              <>
                <Button variant="secondary" to={editPath} icon={Pencil}>
                  Edit Project
                </Button>
                <Button variant="dangerOutline" icon={Lock} onClick={() => setClosing(true)}>
                  Close Project
                </Button>
              </>
            )}
          </>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4 2xl:gap-6">
        <StatCard
          icon={Wallet}
          label="Planned Budget"
          value={formatBDT(project.budget)}
          note={`Last updated ${formatDate(project.budgetUpdatedAt)}`}
        />
        <StatCard
          icon={Calendar}
          label="Duration"
          value={formatDuration(project.startDate, project.endDate)}
          note={`${start} – ${end}`}
        />
        <StatCard icon={Clock} label="Time Elapsed" value={`${percent}%`} note={`${elapsedDays} of ${plural(totalDays, 'day')}`} />
        <StatCard icon={CircleCheck} label="Days Remaining" value={plural(remainingDays, 'day')} note={`Expected end ${end}`} />
      </div>

      <WithSidebar
        aside={
          <>
            <Card>
              <CardTitle title="Timeline" />
              <div className="p-6 text-[13px]">
                <div className="flex justify-between gap-4">
                  <span className="font-semibold">{percent}% of time used</span>
                  <span className="text-muted">Today · {formatDate(today)}</span>
                </div>
                <div
                  role="progressbar"
                  aria-label="Time used"
                  aria-valuenow={percent}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  className="my-3 h-2.5 overflow-hidden rounded-full bg-gray-100"
                >
                  <div className="h-full rounded-full bg-action" style={{ width: `${percent}%` }} />
                </div>
                <div className="flex justify-between gap-4">
                  <p>
                    <span className="block text-muted">Start</span>
                    <span className="font-medium">{start}</span>
                  </p>
                  <p className="text-right">
                    <span className="block text-muted">Expected end</span>
                    <span className="font-medium">{end}</span>
                  </p>
                </div>
              </div>
            </Card>
            <Card>
              <CardTitle title="Recent activity" />
              <ul className="grid gap-5 p-6">
                {project.activity.slice(0, 5).map(({ kind, text, at }, index) => (
                  <li key={index} className="flex gap-3">
                    <span className={`mt-1.5 size-2 shrink-0 rounded-full ${ACTIVITY_DOTS[kind]}`} aria-hidden="true" />
                    <div className="min-w-0">
                      <p className="text-sm font-medium break-words">{text}</p>
                      <p className="text-[13px] text-muted">{formatDate(at)}</p>
                    </div>
                  </li>
                ))}
              </ul>
            </Card>
          </>
        }
      >
        <div className="grid gap-6">
          <PurchasingCard id={id} isClosed={isClosed} />
          <Card>
            <CardTitle
              title="Project information"
              action={
                !isClosed && (
                  <Link to={editPath} className="inline-flex items-center gap-1.5 text-sm font-semibold text-action hover:underline">
                    <Pencil size={16} aria-hidden="true" /> Edit
                  </Link>
                )
              }
            />
            <Facts
              className="p-6 sm:grid-cols-2"
              items={[
                ['Project name', project.name],
                ['Project type', project.type],
                ['Status', <Badge key="status" status={project.status} />],
                ['Project ID', project.id],
                ['Expected start date', start],
                ['Expected end date', end],
                ['Planned budget', formatBDT(project.budget)],
                ['Created on', formatDate(project.createdAt)],
              ]}
            />
          </Card>
          <Card>
            <CardTitle title="Site location" />
            <div className="grid gap-6 p-6 lg:grid-cols-[1fr_38%]">
              <Facts
                className="content-start sm:grid-cols-2"
                items={[
                  ['Division', project.division],
                  ['District', project.district],
                  ['Area / Thana', project.area],
                  ['Address', project.address || 'Not set'],
                ]}
              />
              <MapSketch label={site} />
            </div>
          </Card>
        </div>
      </WithSidebar>

      <CloseProjectDialog
        open={closing}
        projectName={project.name}
        onClose={() => setClosing(false)}
        onConfirm={async (details) => {
          await closeProject(project, details)
          setClosing(false)
        }}
      />
    </>
  )
}
