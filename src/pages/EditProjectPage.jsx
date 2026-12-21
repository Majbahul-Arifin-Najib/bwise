import { useState } from 'react'
import { Lock } from 'lucide-react'
import { Navigate, useNavigate, useParams } from 'react-router'
import CloseProjectDialog from '../components/CloseProjectDialog.jsx'
import ProjectForm from '../components/ProjectForm.jsx'
import { Button, Card, DangerCard, PageHeader, WithSidebar } from '../components/ui.jsx'
import { formatDate, formatDateTime } from '../lib/dates.js'
import { projectToForm } from '../lib/records.js'
import { useStore } from '../store.jsx'

export default function EditProjectPage() {
  const { id } = useParams()
  const { account, projects, saveProject, closeProject } = useStore()
  const navigate = useNavigate()
  const [closing, setClosing] = useState(false)

  const project = projects.find((p) => p.id === id)
  if (!project) return <Navigate to="/projects" replace />
  const detailsPath = `/projects/${id}`
  if (project.status === 'Closed') return <Navigate to={detailsPath} replace />

  const info = [
    ['Project ID', project.id],
    ['Created on', formatDate(project.createdAt)],
    ['Last updated', formatDate(project.updatedAt)],
    ['Managed by', account.name],
  ]

  return (
    <>
      <PageHeader
        crumbs={[
          { label: 'Projects', to: '/projects' },
          { label: project.name, to: detailsPath },
          { label: 'Edit' },
        ]}
        title="Edit Project"
        badge={project.status}
        subtitle={`Update the details of ${project.name}. Every change is saved in the project history.`}
      />
      <WithSidebar
        aside={
          <>
            <Card className="p-6">
              <h2 className="text-lg font-semibold">Project info</h2>
              <dl className="mt-4 grid gap-4 text-sm">
                {info.map(([label, value]) => (
                  <div key={label} className="flex justify-between gap-4">
                    <dt className="text-muted">{label}</dt>
                    <dd className="text-right font-medium">{value}</dd>
                  </div>
                ))}
              </dl>
            </Card>
            <DangerCard
              title="Close this project"
              text="Use this when the work is finished or the project is cancelled. The project becomes read-only and its open material requirements are closed."
              action={
                <Button variant="dangerOutline" icon={Lock} onClick={() => setClosing(true)}>
                  Close Project
                </Button>
              }
            />
          </>
        }
      >
        <ProjectForm
          key={id}
          initial={projectToForm(project)}
          onSubmit={async (form) => {
            await saveProject(project, form)
            navigate(detailsPath)
          }}
          cancelTo={detailsPath}
          submitLabel="Save Changes"
          footerNote={`Last saved ${formatDateTime(project.updatedAt)}`}
        />
      </WithSidebar>
      <CloseProjectDialog
        open={closing}
        projectName={project.name}
        onClose={() => setClosing(false)}
        onConfirm={async (details) => {
          await closeProject(project, details)
          navigate(detailsPath)
        }}
      />
    </>
  )
}
