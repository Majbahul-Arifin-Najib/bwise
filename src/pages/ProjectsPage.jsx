import { useState } from 'react'
import { Building2, CalendarCheck, Eye, HardHat, House, Info, Pencil, Plus, Wallet } from 'lucide-react'
import { Link } from 'react-router'
import { Badge, Button, Card, FilterTabs, IconBox, PAGE_SIZE, PageHeader, Pagination, StatCard, TableHead } from '../components/ui.jsx'
import { STATUS_GUIDE } from '../data/options.js'
import { formatDate } from '../lib/dates.js'
import { formatBDT } from '../lib/numbers.js'
import { siteLabel } from '../lib/records.js'
import { useStore } from '../store.jsx'

function EmptyState() {
  const audiences = [
    [House, 'Building your own home', 'Individuals can manage their own house project from start to finish.'],
    [Building2, 'Running a construction firm', 'Firms can manage several projects at the same time from one account.'],
  ]
  return (
    <>
      <Card className="flex flex-col items-center px-6 py-20 text-center">
        <span className="flex size-24 items-center justify-center rounded-full bg-action-soft text-action">
          <Building2 size={44} aria-hidden="true" />
        </span>
        <h2 className="mt-6 text-2xl font-bold">You don't have any projects yet</h2>
        <p className="mt-2 mb-5 max-w-lg text-muted">
          Create your first project to import material estimates, find nearby sellers and keep track of
          your budget.
        </p>
        <Button to="/projects/new" icon={Plus}>
          Create your first project
        </Button>
        <p className="mt-5 flex items-center gap-2 rounded-lg bg-gray-100 px-4 py-2 text-sm text-muted">
          <Info size={16} className="shrink-0" aria-hidden="true" />
          Building your own house? Choose "Residential house" as the project type.
        </p>
      </Card>
      <div className="mt-6 grid gap-6 md:grid-cols-2">
        {audiences.map(([icon, title, text]) => (
          <Card key={title} className="flex items-center gap-4 p-5">
            <IconBox icon={icon} size={40} tone="bg-gray-100 text-ink" />
            <div>
              <h2 className="font-semibold">{title}</h2>
              <p className="text-sm text-muted">{text}</p>
            </div>
          </Card>
        ))}
      </div>
    </>
  )
}

// Follows the rough layout of "3. Ongoing project", which was too small to read in the screenshots.
function ProjectList({ projects }) {
  const [tab, setTab] = useState('All')
  const [page, setPage] = useState(1)

  const countOf = (status) => projects.filter((p) => p.status === status).length
  const tabs = [
    { label: 'All', count: projects.length },
    ...STATUS_GUIDE.map(([label]) => ({ label, count: countOf(label) })),
  ]
  const filtered = tab === 'All' ? projects : projects.filter((p) => p.status === tab)
  const visible = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)
  const totalBudget = projects.reduce((sum, p) => sum + p.budget, 0)

  return (
    <>
      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4 2xl:gap-6">
        <StatCard icon={Building2} label="Total Projects" value={projects.length} note="All statuses" />
        <StatCard icon={HardHat} label="In Progress" value={countOf('In Progress')} note="Work is going on" />
        <StatCard icon={CalendarCheck} label="Planning" value={countOf('Planning')} note="Not started yet" />
        <StatCard icon={Wallet} label="Total Planned Budget" value={formatBDT(totalBudget)} note="All projects" />
      </div>
      <Card>
        <div className="p-4">
          <FilterTabs
            tabs={tabs}
            active={tab}
            onChange={(next) => {
              setTab(next)
              setPage(1)
            }}
          />
        </div>
        <div className="relative overflow-x-auto">
          <table className="w-full min-w-[1000px] text-sm">
            <TableHead columns={['Project', 'Type', 'Site location', 'Planned budget', 'Timeline', 'Status', 'Actions']} />
            <tbody>
              {visible.map((project) => (
                <tr key={project.id} className="border-b border-line">
                  <td className="px-6 py-4">
                    <Link to={`/projects/${project.id}`} className="text-[15px] font-semibold hover:underline">
                      {project.name}
                    </Link>
                    <p className="text-[13px] text-muted">{project.id}</p>
                  </td>
                  <td className="px-6 py-4">{project.type}</td>
                  <td className="px-6 py-4">
                    {siteLabel(project)}, {project.district}
                  </td>
                  <td className="px-6 py-4 font-semibold whitespace-nowrap">{formatBDT(project.budget)}</td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    {formatDate(project.startDate)} – {formatDate(project.endDate)}
                  </td>
                  <td className="px-6 py-4">
                    <Badge status={project.status} />
                  </td>
                  <td className="px-6 py-4">
                    <div className="flex justify-end gap-2">
                      <Link
                        to={`/projects/${project.id}`}
                        aria-label={`View ${project.name}`}
                        className="rounded-lg border border-line p-2 hover:bg-gray-50"
                      >
                        <Eye size={18} aria-hidden="true" />
                      </Link>
                      {project.status !== 'Closed' && (
                        <Link
                          to={`/projects/${project.id}/edit`}
                          aria-label={`Edit ${project.name}`}
                          className="rounded-lg border border-line p-2 hover:bg-gray-50"
                        >
                          <Pencil size={18} aria-hidden="true" />
                        </Link>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
              {!visible.length && (
                <tr className="border-b border-line">
                  <td colSpan={7} className="px-6 py-10 text-center text-muted">
                    No {tab.toLowerCase()} projects.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <Pagination page={page} total={filtered.length} noun="projects" onChange={setPage} />
      </Card>
    </>
  )
}

export default function ProjectsPage() {
  const { projects } = useStore()
  return (
    <>
      <PageHeader
        title="My Projects"
        subtitle="Create and manage all your construction projects in one place."
        actions={
          <Button to="/projects/new" icon={Plus}>
            New Project
          </Button>
        }
      />
      {projects.length ? <ProjectList projects={projects} /> : <EmptyState />}
    </>
  )
}
