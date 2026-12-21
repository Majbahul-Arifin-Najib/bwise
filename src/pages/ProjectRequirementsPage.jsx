// Member-3 (1.3): publishing and managing a project's material requirements.
import { useState } from 'react'
import { Calendar, Handshake, Lock, MapPin, Pencil, Plus, Trash2 } from 'lucide-react'
import { useParams } from 'react-router'
import Dialog, { DialogFooter } from '../components/Dialog.jsx'
import LoadState from '../components/LoadState.jsx'
import RequirementForm from '../components/RequirementForm.jsx'
import { Button, Card, PageHeader, Pill } from '../components/ui.jsx'
import { formatDate, plural } from '../lib/dates.js'
import { formatNumber } from '../lib/numbers.js'
import { ITEM_CATEGORIES } from '../lib/validateEstimate.js'
import { useLoad } from '../lib/useLoad.js'
import { useStore } from '../store.jsx'

export const STATUS_TONES = { open: 'bg-green-100 text-green-800', closed: 'bg-gray-200 text-gray-700' }

export function RequirementFacts({ requirement }) {
  return (
    <span className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
      <span className="inline-flex items-center gap-1">
        <MapPin size={14} aria-hidden="true" /> {requirement.area}
      </span>
      {requirement.neededBy && (
        <span className="inline-flex items-center gap-1">
          <Calendar size={14} aria-hidden="true" /> Needed by {formatDate(requirement.neededBy)}
        </span>
      )}
      <span>Published {formatDate(requirement.publishedAt)}</span>
      <span>
        {plural(requirement.offers.total, 'offer')}
        {requirement.offers.waiting > 0 && `, ${requirement.offers.waiting} waiting for you`}
      </span>
    </span>
  )
}

function ItemList({ items }) {
  return (
    <ul className="mt-4 divide-y divide-line rounded-lg border border-line text-sm">
      {items.map((item) => (
        <li key={item.id} className="flex flex-wrap justify-between gap-x-4 gap-y-1 px-4 py-2.5">
          <span className="min-w-0 break-words">
            {item.name} <span className="text-muted">· {ITEM_CATEGORIES[item.category]}</span>
          </span>
          <span className="font-medium whitespace-nowrap">
            {formatNumber(item.quantity)} {item.unit}
          </span>
        </li>
      ))}
    </ul>
  )
}

function RequirementCard({ requirement, project, estimations, base, onChanged, onClose, onDelete }) {
  const { request } = useStore()
  const [editing, setEditing] = useState(false)
  const canEdit = project.open && requirement.editable

  if (editing) {
    return (
      <Card className="p-6">
        <h2 className="mb-5 text-lg font-semibold">Edit requirement</h2>
        <RequirementForm
          requirement={requirement}
          project={project}
          estimations={estimations}
          submitLabel="Save changes"
          onCancel={() => setEditing(false)}
          onSave={async (body) => {
            onChanged(await request('PUT', `${base}/${requirement.id}`, body))
            setEditing(false)
          }}
        />
      </Card>
    )
  }

  return (
    <Card className="p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg font-semibold break-words">{requirement.title}</h2>
            <Pill label={requirement.status === 'open' ? 'Open' : 'Closed'} tone={STATUS_TONES[requirement.status]} />
          </div>
          <RequirementFacts requirement={requirement} />
        </div>
        <div className="flex flex-wrap gap-2">
          {canEdit && (
            <Button variant="secondary" icon={Pencil} onClick={() => setEditing(true)}>
              Edit<span className="sr-only"> {requirement.title}</span>
            </Button>
          )}
          {requirement.status === 'open' && project.open && (
            <Button variant="secondary" icon={Lock} onClick={() => onClose(requirement)}>
              Close<span className="sr-only"> {requirement.title}</span>
            </Button>
          )}
          {requirement.deletable && (
            <Button variant="dangerOutline" icon={Trash2} onClick={() => onDelete(requirement)}>
              Delete<span className="sr-only"> {requirement.title}</span>
            </Button>
          )}
        </div>
      </div>
      {requirement.description && <p className="mt-3 text-sm break-words">{requirement.description}</p>}
      <ItemList items={requirement.items} />
      {requirement.status === 'open' && !requirement.editable && (
        <p className="mt-3 text-[13px] text-muted">
          Sellers have sent offers, so the items are fixed. Close this requirement to stop new offers.
        </p>
      )}
      {requirement.offers.total > 0 && (
        <div className="mt-4">
          <Button variant="secondary" icon={Handshake} to={`/projects/${project.id}/offers`}>
            View offers
          </Button>
        </div>
      )}
    </Card>
  )
}

export default function ProjectRequirementsPage() {
  const { id } = useParams()
  const { request } = useStore()
  const base = `/projects/${encodeURIComponent(id)}/requirements`
  const { data, error, retry, setData } = useLoad(base)
  const [publishing, setPublishing] = useState(false)
  const [confirm, setConfirm] = useState(null) // { kind: 'close' | 'delete', requirement }
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')
  if (!data) return <LoadState error={error} retry={retry} />
  const { project, requirements, estimations } = data

  const replace = (changed) =>
    setData({ ...data, requirements: requirements.map((r) => (r.id === changed.id ? changed : r)) })

  const act = async () => {
    setBusy(true)
    setActionError('')
    try {
      const path = `${base}/${confirm.requirement.id}`
      if (confirm.kind === 'close') await request('POST', `${path}/close`, {})
      else await request('DELETE', path)
      setConfirm(null)
      retry()
    } catch (problem) {
      setActionError(problem.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHeader
        crumbs={[
          { label: 'Projects', to: '/projects' },
          { label: project.name, to: `/projects/${project.id}` },
          { label: 'Material requirements' },
        ]}
        title="Material requirements"
        subtitle="Publish the materials you need. Sellers who supply them see the requirement and send price offers."
        actions={
          project.open &&
          !publishing && (
            <Button icon={Plus} onClick={() => setPublishing(true)}>
              Publish requirement
            </Button>
          )
        }
      />
      {!project.open && (
        <Card className="mb-6 px-6 py-4 text-sm text-muted">This project is {project.status.toLowerCase()}, so its requirements are read-only.</Card>
      )}
      {publishing && (
        <Card className="mb-6 p-6">
          <h2 className="mb-5 text-lg font-semibold">New requirement</h2>
          <RequirementForm
            project={project}
            estimations={estimations}
            submitLabel="Publish requirement"
            onCancel={() => setPublishing(false)}
            onSave={async (body) => {
              const created = await request('POST', base, body)
              setData({ ...data, requirements: [created, ...requirements] })
              setPublishing(false)
            }}
          />
        </Card>
      )}
      {!requirements.length && !publishing && (
        <Card className="px-6 py-16 text-center text-muted">
          No requirements yet. Publish one so sellers can send you price offers.
        </Card>
      )}
      <div className="grid gap-6">
        {requirements.map((requirement) => (
          <RequirementCard
            key={requirement.id}
            requirement={requirement}
            project={project}
            estimations={estimations}
            base={base}
            onChanged={replace}
            onClose={(r) => setConfirm({ kind: 'close', requirement: r })}
            onDelete={(r) => setConfirm({ kind: 'delete', requirement: r })}
          />
        ))}
      </div>
      <Dialog
        open={Boolean(confirm)}
        onClose={() => {
          setConfirm(null)
          setActionError('')
        }}
        title={confirm?.kind === 'delete' ? 'Delete this requirement?' : 'Close this requirement?'}
        text={
          confirm?.kind === 'delete'
            ? `“${confirm.requirement.title}” is removed for good. No seller has sent an offer for it.`
            : `Sellers can no longer send offers for “${confirm?.requirement.title}”. Offers already sent stay as they are.`
        }
      >
        {actionError && (
          <p role="alert" className="mx-6 mt-4 text-sm text-danger-text sm:mx-7">
            {actionError}
          </p>
        )}
        <DialogFooter>
          <Button variant="secondary" onClick={() => setConfirm(null)}>
            Cancel
          </Button>
          <Button variant={confirm?.kind === 'delete' ? 'danger' : 'primary'} disabled={busy} onClick={act}>
            {confirm?.kind === 'delete' ? 'Delete' : 'Close requirement'}
          </Button>
        </DialogFooter>
      </Dialog>
    </>
  )
}
