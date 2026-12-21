// The lists live in shared/options.json, which the Flask server also checks against.
import {
  Bath, BrickWall, Cylinder, Droplets, Hexagon, Layers, Mountain, Package, Toilet, Wrench,
} from 'lucide-react'
import options from '../../shared/options.json'

export const PROJECT_TYPES = options.projectTypes
// "Closed" is only reached through the close dialog, so the form does not offer it.
export const EDITABLE_STATUSES = options.editableStatuses
export const CLOSE_REASONS = options.closeReasons
export const DISTRICTS = options.districts
export const UNITS = options.units
export const STOCK_LEVELS = options.stockLevels
export const ACCOUNT_TYPES = options.accountTypes

export const STATUS_GUIDE = [
  ['Planning', 'Not started yet'],
  ['In Progress', 'Work is going on'],
  ['On Hold', 'Paused for now'],
  ['Completed', 'Work is finished'],
  ['Closed', 'Closed, read-only'],
]

/** The categories a seller may list, by account type. */
export const categoriesFor = (accountType) => Object.keys(options.categories[accountType] ?? {})

export const CATEGORY_STYLES = {
  Cement: { Icon: Package, tone: 'bg-slate-200 text-slate-600' },
  'Steel Rod': { Icon: Layers, tone: 'bg-blue-100 text-blue-600' },
  Bricks: { Icon: BrickWall, tone: 'bg-[#ffe4d6] text-action' },
  Sand: { Icon: Mountain, tone: 'bg-amber-100 text-yellow-700' },
  Stone: { Icon: Hexagon, tone: 'bg-gray-200 text-gray-600' },
  Basin: { Icon: Bath, tone: 'bg-blue-100 text-blue-600' },
  Commode: { Icon: Toilet, tone: 'bg-slate-200 text-slate-600' },
  Tap: { Icon: Droplets, tone: 'bg-[#ffe4d6] text-action' },
  Pipe: { Icon: Cylinder, tone: 'bg-amber-100 text-yellow-700' },
  Fittings: { Icon: Wrench, tone: 'bg-gray-200 text-gray-600' },
}
