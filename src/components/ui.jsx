import { Fragment } from 'react'
import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router'

const BUTTON_BASE =
  'inline-flex h-11 items-center justify-center gap-2 rounded-lg px-5 text-[15px] font-semibold whitespace-nowrap focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action disabled:cursor-not-allowed disabled:opacity-60'
const BUTTON_VARIANTS = {
  primary: 'bg-action text-white hover:bg-action-hover',
  secondary: 'border border-line bg-white text-ink hover:bg-gray-50',
  dangerOutline: 'border border-red-300 bg-white text-danger-text hover:bg-red-50',
  danger: 'bg-danger text-white hover:bg-danger-hover',
}

/** A button, or a link that looks like one when `to` (a page) or `href` (a file to download) is given. */
export function Button({ variant = 'primary', to, href, icon: Icon, children, ...props }) {
  const className = `${BUTTON_BASE} ${BUTTON_VARIANTS[variant]}`
  const content = (
    <>
      {Icon && <Icon size={18} aria-hidden="true" />}
      {children}
    </>
  )
  if (href) {
    return (
      <a href={href} className={className} {...props}>
        {content}
      </a>
    )
  }
  if (to) {
    return (
      <Link to={to} className={className} {...props}>
        {content}
      </Link>
    )
  }
  return (
    <button type="button" className={className} {...props}>
      {content}
    </button>
  )
}

export function Card({ className = '', children }) {
  return <section className={`rounded-xl border border-line bg-white ${className}`}>{children}</section>
}

export function IconBox({ icon: Icon, size = 48, tone = 'bg-action-soft text-action' }) {
  return (
    <span
      className={`flex shrink-0 items-center justify-center rounded-lg ${tone}`}
      style={{ width: size, height: size }}
    >
      <Icon size={size / 2} aria-hidden="true" />
    </span>
  )
}

const BADGE_TONES = {
  Planning: 'bg-blue-100 text-blue-700',
  'In Progress': 'bg-orange-100 text-action',
  'On Hold': 'bg-amber-100 text-yellow-800',
  Completed: 'bg-green-100 text-green-800',
  Closed: 'bg-gray-200 text-gray-700',
  'In stock': 'bg-green-100 text-green-800',
  'Low stock': 'bg-amber-100 text-yellow-800',
  'Out of stock': 'bg-red-100 text-red-700',
}

export function Badge({ status }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[13px] leading-none font-medium whitespace-nowrap ${BADGE_TONES[status]}`}
    >
      <span className="size-1.5 rounded-full bg-current" aria-hidden="true" />
      {status}
    </span>
  )
}

/** A coloured status label; `tone` gives its colours. */
export function Pill({ label, tone }) {
  return (
    <span className={`inline-block rounded-full px-2.5 py-1 text-[13px] leading-none font-medium whitespace-nowrap ${tone}`}>
      {label}
    </span>
  )
}

export function StatCard({ icon, label, value, note }) {
  return (
    <Card className="flex items-center gap-4 p-5">
      <IconBox icon={icon} />
      <div className="min-w-0">
        <p className="text-sm text-muted">{label}</p>
        <p className="text-2xl font-bold break-words 2xl:text-[28px] 2xl:leading-9">{value}</p>
        <p className="text-[13px] text-muted">{note}</p>
      </div>
    </Card>
  )
}

/** `crumbs` is a list of { label, to }; the last one is the current page. */
export function PageHeader({ crumbs, title, badge, subtitle, actions }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        {crumbs && (
          <nav aria-label="Breadcrumb" className="mb-6 flex flex-wrap items-center gap-2 text-sm">
            {crumbs.map(({ label, to }, index) => (
              <Fragment key={label}>
                {index > 0 && <ChevronRight size={14} className="text-muted" aria-hidden="true" />}
                {to ? (
                  <Link to={to} className="font-medium text-action hover:underline">
                    {label}
                  </Link>
                ) : (
                  <span aria-current="page" className="text-muted">
                    {label}
                  </span>
                )}
              </Fragment>
            ))}
          </nav>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-[28px] leading-10 font-bold tracking-tight break-words sm:text-[32px]">
            {title}
          </h1>
          {badge && <Badge status={badge} />}
        </div>
        <div className="mt-1 text-base text-muted">{subtitle}</div>
      </div>
      {actions && <div className="flex flex-wrap gap-3">{actions}</div>}
    </div>
  )
}

/** Main column with the 480px sidebar from the design; stacks on smaller screens. */
export function WithSidebar({ children, aside }) {
  return (
    <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_360px] 2xl:grid-cols-[minmax(0,1fr)_480px] 2xl:gap-8">
      {children}
      <aside className="grid gap-6">{aside}</aside>
    </div>
  )
}

export function DangerCard({ title, text, action }) {
  return (
    <section className="rounded-xl border border-red-200 bg-white p-6">
      <h2 className="text-lg font-semibold text-danger-text">{title}</h2>
      <p className="mt-3 mb-4 text-sm text-muted">{text}</p>
      {action}
    </section>
  )
}

export function TipList({ title, tips }) {
  return (
    <Card className="p-6">
      <h2 className="text-lg font-semibold">{title}</h2>
      <ul className="mt-4 grid gap-4">
        {tips.map(({ icon, title: tipTitle, text }) => (
          <li key={tipTitle} className="flex gap-4">
            <IconBox icon={icon} size={36} />
            <div>
              <p className="text-[15px] font-semibold">{tipTitle}</p>
              <p className="text-[13px] text-muted">{text}</p>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  )
}

/** The last column is right-aligned when it holds actions. */
export function TableHead({ columns }) {
  return (
    <thead className="border-y border-line bg-gray-50">
      <tr>
        {columns.map((label) => (
          <th
            key={label}
            scope="col"
            className={`px-6 py-3 text-xs font-semibold tracking-wide text-muted uppercase ${
              label === 'Actions' ? 'text-right' : 'text-left'
            }`}
          >
            {label}
          </th>
        ))}
      </tr>
    </thead>
  )
}

export function FilterTabs({ tabs, active, onChange }) {
  return (
    <div className="flex flex-wrap gap-1" role="group" aria-label="Filter by status">
      {tabs.map(({ label, count }) => {
        const isActive = label === active
        return (
          <button
            key={label}
            type="button"
            aria-pressed={isActive}
            onClick={() => onChange(label)}
            className={`inline-flex h-9 items-center gap-2 rounded-lg px-3.5 text-sm font-medium focus-visible:outline-2 focus-visible:outline-action ${
              isActive ? 'bg-ink text-white' : 'hover:bg-gray-100'
            }`}
          >
            {label}
            <span
              className={`rounded-full px-2 py-0.5 text-xs ${isActive ? 'bg-white/20' : 'bg-gray-100 text-muted'}`}
            >
              {count}
            </span>
          </button>
        )
      })}
    </div>
  )
}

const PAGE_BUTTON =
  'h-9 rounded-lg border border-line px-3.5 text-sm disabled:cursor-not-allowed disabled:text-gray-400 enabled:hover:bg-gray-50'

export const PAGE_SIZE = 10

export function Pagination({ page, total, noun, onChange }) {
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE))
  const shown = Math.min(PAGE_SIZE, total - (page - 1) * PAGE_SIZE)
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 px-6 py-4">
      <p className="text-sm text-muted">
        Showing {shown} of {total} {noun}
      </p>
      <div className="flex gap-2">
        <button type="button" className={PAGE_BUTTON} disabled={page === 1} onClick={() => onChange(page - 1)}>
          Previous
        </button>
        {Array.from({ length: pageCount }, (_, i) => i + 1).map((n) => (
          <button
            key={n}
            type="button"
            aria-label={`Page ${n}`}
            aria-current={n === page ? 'page' : undefined}
            onClick={() => onChange(n)}
            className={`h-9 min-w-9 rounded-lg text-sm font-semibold ${
              n === page ? 'bg-ink text-white' : 'border border-line hover:bg-gray-50'
            }`}
          >
            {n}
          </button>
        ))}
        <button type="button" className={PAGE_BUTTON} disabled={page === pageCount} onClick={() => onChange(page + 1)}>
          Next
        </button>
      </div>
    </div>
  )
}
