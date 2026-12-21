// Member-3 (1.3): every requirement across the manager's projects.
import { useState } from 'react'
import { ChevronRight, FolderKanban } from 'lucide-react'
import { Link } from 'react-router'
import LoadState from '../components/LoadState.jsx'
import { Button, Card, FilterTabs, PageHeader, Pill } from '../components/ui.jsx'
import { plural } from '../lib/dates.js'
import { useLoad } from '../lib/useLoad.js'
import { RequirementFacts, STATUS_TONES } from './ProjectRequirementsPage.jsx'

const TABS = { All: () => true, Open: (r) => r.status === 'open', Closed: (r) => r.status === 'closed' }

export default function MyRequirementsPage() {
  const { data, error, retry } = useLoad('/my-requirements')
  const [tab, setTab] = useState('All')

  return (
    <>
      <PageHeader
        title="My requirements"
        subtitle="Materials you published for sellers, across all your projects. Open a project to publish a new one."
        actions={
          <Button variant="secondary" icon={FolderKanban} to="/projects">
            Projects
          </Button>
        }
      />
      {!data && <LoadState error={error} retry={retry} />}
      {data && !data.length && (
        <Card className="px-6 py-16 text-center text-muted">
          You have not published any requirements yet. Open a project and choose Material requirements.
        </Card>
      )}
      {data?.length > 0 && (
        <>
          <div className="mb-4">
            <FilterTabs
              tabs={Object.entries(TABS).map(([label, keep]) => ({ label, count: data.filter(keep).length }))}
              active={tab}
              onChange={setTab}
            />
          </div>
          <Card>
            <ul className="divide-y divide-line">
              {data.filter(TABS[tab]).map((requirement) => (
                <li key={requirement.id}>
                  <Link
                    to={`/projects/${requirement.project.id}/requirements`}
                    className="flex items-center gap-4 px-6 py-5 hover:bg-gray-50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-action"
                  >
                    <span className="min-w-0 flex-1">
                      <span className="flex flex-wrap items-center gap-2">
                        <span className="text-[15px] font-semibold break-words">{requirement.title}</span>
                        <Pill
                          label={requirement.status === 'open' ? 'Open' : 'Closed'}
                          tone={STATUS_TONES[requirement.status]}
                        />
                      </span>
                      <span className="mt-0.5 block text-sm">
                        {requirement.project.name} · {plural(requirement.itemCount, 'item')}
                      </span>
                      <RequirementFacts requirement={requirement} />
                    </span>
                    <ChevronRight size={18} className="shrink-0 text-muted" aria-hidden="true" />
                  </Link>
                </li>
              ))}
            </ul>
          </Card>
        </>
      )}
    </>
  )
}
