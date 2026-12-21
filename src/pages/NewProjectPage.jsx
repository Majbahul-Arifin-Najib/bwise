import { Lock, MapPin, Wallet } from 'lucide-react'
import { useNavigate } from 'react-router'
import ProjectForm from '../components/ProjectForm.jsx'
import { Badge, Card, PageHeader, TipList, WithSidebar } from '../components/ui.jsx'
import { STATUS_GUIDE } from '../data/options.js'
import { EMPTY_PROJECT } from '../lib/records.js'
import { useStore } from '../store.jsx'

const TIPS = [
  {
    icon: Wallet,
    title: 'Planned budget',
    text: 'BuildWise compares this with the expected material cost once you import an estimation.',
  },
  { icon: MapPin, title: 'Site location', text: 'Used to find sellers near your site in the marketplace.' },
  { icon: Lock, title: 'Closing a project', text: 'Closed projects stay visible, but can no longer be edited.' },
]

export default function NewProjectPage() {
  const { addProject } = useStore()
  const navigate = useNavigate()

  return (
    <>
      <PageHeader
        crumbs={[{ label: 'Projects', to: '/projects' }, { label: 'New Project' }]}
        title="Create New Project"
        subtitle="Fill in the details below. You can change them later from the project page."
      />
      <WithSidebar
        aside={
          <>
            <TipList title="Before you start" tips={TIPS} />
            <Card className="p-6">
              <h2 className="text-lg font-semibold">Project status guide</h2>
              <dl className="mt-4 grid gap-3">
                {STATUS_GUIDE.map(([status, text]) => (
                  <div key={status} className="grid grid-cols-[132px_1fr] items-center">
                    <dt>
                      <Badge status={status} />
                    </dt>
                    <dd className="text-sm text-muted">{text}</dd>
                  </div>
                ))}
              </dl>
            </Card>
          </>
        }
      >
        <ProjectForm
          isNew
          initial={EMPTY_PROJECT}
          onSubmit={async (form) => {
            const project = await addProject(form)
            navigate(`/projects/${project.id}`)
          }}
          cancelTo="/projects"
          submitLabel="Create Project"
          footerNote="* Required fields"
        />
      </WithSidebar>
    </>
  )
}
